using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.CompilerServices;
using TMPro;
using UnityEngine;

namespace Thrust.ScriptLayout;

public static class ScriptLayout
{
    private const char Filler = '\uE200';
    private static readonly Lazy<ShapeMap> Maps = new(() => new ShapeMap());
    private static readonly ConditionalWeakTable<TMP_Text, RtlMesh> Layouts = new();
    private static bool unavailable;

    public static float CharacterSpacing(float spacing, uint glyph)
    {
        if (glyph == Filler) return 0;
        if (spacing == 0 || glyph < Filler || glyph >= 0xF900 ||
            !Maps.Value.Roles.TryGetValue((char)glyph, out char role)) return spacing;
        return Script(role) >= 3 ? 0 : spacing;
    }

    // A null result leaves the original TMP backing array in use.
    public static string? Prepare(TMP_Text owner, uint[] source, int count)
    {
        if (unavailable || count == 0 || owner.isRightToLeftText) return null;
        bool complex = false;
        for (int i = 0; i < count; i++)
        {
            if (source[i] <= 0xFFFF && Script((char)source[i]) != 0)
            {
                complex = true;
                break;
            }
        }
        if (!complex) return null;
        if (owner.GetComponentInParent<TMP_InputField>()?.textComponent == owner) return null;

        try
        {
            var logical = new char[count];
            for (int i = 0; i < count; i++) logical[i] = (char)source[i];
            var display = (char[])logical.Clone();
            bool rtl = Array.Exists(logical, IsRtl);
            if (rtl)
            {
                Layouts.GetValue(owner, text => new RtlMesh(text));
                Mirror(logical, display, owner.richText);
            }
            Substitute(logical, display, owner.richText);
            return new string(display);
        }
        catch (Exception error)
        {
            unavailable = true;
            Debug.LogError("THRUST script layout disabled: " + error);
            return null;
        }
    }

    private static int Script(char ch)
    {
        switch (char.GetUnicodeCategory(ch))
        {
            case UnicodeCategory.UppercaseLetter:
            case UnicodeCategory.LowercaseLetter:
            case UnicodeCategory.TitlecaseLetter:
            case UnicodeCategory.ModifierLetter:
            case UnicodeCategory.OtherLetter:
            case UnicodeCategory.NonSpacingMark:
            case UnicodeCategory.SpacingCombiningMark:
            case UnicodeCategory.EnclosingMark:
                if (ch >= '\u0590' && ch <= '\u05FF') return 1;
                if (ch >= '\u0600' && ch <= '\u08FF') return 2;
                if (ch >= '\u0900' && ch <= '\u097F') return 3;
                if (ch >= '\u0E00' && ch <= '\u0E7F') return 4;
                break;
        }
        return 0;
    }

    private static bool IsRtl(char ch) => ch >= '\u0590' && ch <= '\u08FF';

    private static int TagEnd(char[] text, int start, bool richText)
    {
        if (!richText || text[start] != '<' || start + 1 >= text.Length) return start;
        char next = text[start + 1];
        if (next != '/' && next != '#' && !char.IsLetter(next)) return start;
        for (int i = start + 1; i < text.Length && text[i] != '<' && text[i] != '\n'; i++)
            if (text[i] == '>') return i + 1;
        return start;
    }

    private static void Substitute(char[] source, char[] display, bool richText)
    {
        var map = Maps.Value;
        for (int start = 0; start < source.Length;)
        {
            int tag = TagEnd(source, start, richText);
            if (tag != start) { start = tag; continue; }
            int script = Script(source[start]);
            if (script == 0) { start++; continue; }
            int end = start + 1;
            while (end < source.Length && (Script(source[end]) == script ||
                   source[end] == '\u200C' || source[end] == '\u200D'))
                end++;
            string run = new(source, start, end - start);
            if (map.Runs.TryGetValue(run, out var clusters))
            {
                // The original game reveals one slot at a time and saves its cursor.
                // Keep its logical UTF-16 indices stable through ligatures and marks.
                Array.Fill(display, Filler, start, run.Length);
                foreach (var cluster in clusters) display[start + cluster.Offset] = cluster.Glyph;
                if (script == 4)
                    foreach (int boundary in Thrust.Text.UnicodeBreaks.LineBreaks(run, "th"))
                        if (boundary < run.Length && display[start + boundary - 1] == Filler)
                            display[start + boundary - 1] = '\u200B';
            }
            start = end;
        }
    }

    private static void Mirror(char[] source, char[] display, bool richText)
    {
        var positions = new List<int>(source.Length);
        var plain = new List<char>(source.Length);
        for (int i = 0; i < source.Length;)
        {
            int tag = TagEnd(source, i, richText);
            if (tag != i) { i = tag; continue; }
            positions.Add(i);
            plain.Add(source[i++]);
        }
        UnicodeLayout.Mirror(plain.ToArray(), (index, glyph) => display[positions[index]] = glyph);
    }

    private sealed class ShapeMap
    {
        public readonly Dictionary<char, char> Roles;
        public readonly Dictionary<string, (char Glyph, int Offset)[]> Runs;

        public ShapeMap()
        {
            using var stream = typeof(ScriptLayout).Assembly.GetManifestResourceStream("shape-map.bin")
                ?? throw new InvalidDataException("Missing font cluster map.");
            using var data = new BinaryReader(stream);
            int roleCount = data.ReadInt32();
            int runCount = data.ReadInt32();
            Roles = new Dictionary<char, char>(roleCount);
            Runs = new Dictionary<string, (char Glyph, int Offset)[]>(runCount, StringComparer.Ordinal);
            for (int i = 0; i < roleCount; i++)
                Roles.Add(checked((char)data.ReadUInt32()), (char)data.ReadUInt16());
            for (int i = 0; i < runCount; i++)
            {
                int keyLength = data.ReadUInt16();
                int clusterCount = data.ReadUInt16();
                var key = new char[keyLength];
                for (int j = 0; j < key.Length; j++) key[j] = (char)data.ReadUInt16();
                var clusters = new (char, int)[clusterCount];
                for (int j = 0; j < clusters.Length; j++)
                    clusters[j] = (checked((char)data.ReadUInt32()), data.ReadUInt16());
                Runs.Add(new string(key), clusters);
            }
            if (stream.Position != stream.Length) throw new InvalidDataException("Unexpected cluster map tail.");
        }
    }

    private sealed class RtlMesh
    {
        private readonly TMP_Text owner;
        public RtlMesh(TMP_Text owner)
        {
            this.owner = owner;
            owner.OnPreRenderText += Arrange;
        }

        private void Arrange(TMP_TextInfo info)
        {
            if (unavailable || owner.isRightToLeftText || info.characterCount == 0) return;
            var logical = new char[info.characterCount];
            bool rtl = false;
            for (int i = 0; i < logical.Length; i++)
            {
                char ch = info.characterInfo[i].character;
                if (ch == Filler) ch = '\u0300';
                else if (Maps.Value.Roles.TryGetValue(ch, out char role)) ch = role;
                logical[i] = ch;
                rtl |= IsRtl(ch);
            }
            if (!rtl) return;
            try
            {
                UnicodeLayout.Reorder(logical, (start, end, bidi) =>
                {
                    for (int index = 0; index < info.lineCount; index++)
                    {
                        ref var line = ref info.lineInfo[index];
                        int first = Math.Max(start, line.firstCharacterIndex);
                        int last = Math.Min(end, line.lastCharacterIndex + 1);
                        while (last > first && (char.IsWhiteSpace(logical[last - 1]) || logical[last - 1] == '\u200B'))
                            last--;
                        if (last > first)
                            bidi.Line(first - start, last - start, (map, right) => Position(info, first, last, map, right));
                    }
                });
            }
            catch (Exception error)
            {
                unavailable = true;
                Debug.LogError("THRUST bidi layout disabled: " + error);
            }
        }

        private void Position(TMP_TextInfo info, int first, int last, int[] map, bool right)
        {
            var chars = info.characterInfo;
            var advances = new float[last - first];
            float left = chars[first].origin;
            float width = 0;
            for (int i = first; i < last; i++)
            {
                float after = i + 1 < last ? chars[i + 1].origin : chars[i].xAdvance;
                float advance = after - chars[i].origin;
                advances[i - first] = advance;
                width += advance;
            }
            float cursor = left;
            // The game's dropdown caption shares its rect with the arrow.
            // Keep its authored alignment so RTL text stays in the label area.
            bool dropdownCaption = owner.GetComponentInParent<TMP_Dropdown>()?.captionText == owner;
            if (right && owner.horizontalAlignment == HorizontalAlignmentOptions.Left && !dropdownCaption)
            {
                float rightEdge = owner.rectTransform.rect.xMax - owner.margin.z;
                float rightStart = rightEdge - width;
                // A contact caption can extend beyond its scroll viewport. In that
                // case keep the authored anchor next to the avatar and reorder there.
                if (FitsScrollViewport(rightStart, rightEdge))
                    cursor = rightStart;
            }
            foreach (int index in map)
            {
                ref var ch = ref chars[first + index];
                float dx = cursor - ch.origin;
                cursor += advances[index];
                ch.origin += dx;
                ch.xAdvance += dx;
                if (!ch.isVisible || dx == 0) continue;
                var delta = new Vector3(dx, 0, 0);
                var vertices = info.meshInfo[ch.materialReferenceIndex].vertices;
                int vertex = ch.vertexIndex;
                for (int corner = 0; corner < 4; corner++) vertices[vertex + corner] += delta;
                ch.bottomLeft += delta;
                ch.topLeft += delta;
                ch.topRight += delta;
                ch.bottomRight += delta;
                ch.vertex_BL.position += delta;
                ch.vertex_TL.position += delta;
                ch.vertex_TR.position += delta;
                ch.vertex_BR.position += delta;
            }
        }

        private bool FitsScrollViewport(float left, float right)
        {
            var viewport = owner.GetComponentInParent<UnityEngine.UI.ScrollRect>()?.viewport;
            var label = owner.rectTransform;
            if (viewport == null || !label.IsChildOf(viewport)) return true;

            float first = viewport.InverseTransformPoint(label.TransformPoint(new Vector3(left, 0, 0))).x;
            float last = viewport.InverseTransformPoint(label.TransformPoint(new Vector3(right, 0, 0))).x;
            var bounds = viewport.rect;
            return Math.Min(first, last) >= bounds.xMin && Math.Max(first, last) <= bounds.xMax;
        }
    }
}
