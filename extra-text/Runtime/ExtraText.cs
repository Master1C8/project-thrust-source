using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace Thrust.ExtraText;

public static partial class ExtraText
{
    public const string EntryName = "ThrustExtra-0.8.3.tsv";
    public const string EntryName083d = "ThrustExtra-0.8.3d.tsv";
    public const string EntryNameSteamDemo = "ThrustExtra-0.8.1.tsv";
    public const long MaxEntryBytes = 4 * 1024 * 1024;

    private static readonly Table Empty = new Table();
    private static readonly Regex FormatSlot = new Regex(@"\{\d+(?:,-?\d+)?(?::[^{}]+)?\}");
    private static Table active = Empty;

    public static void Reset() => active = Empty;

    public static void LoadResult(bool loaded, string zipPath) => Load(loaded, zipPath, EntryName);

    public static void LoadResult083d(bool loaded, string zipPath) => Load(loaded, zipPath, EntryName083d);

    public static void LoadSteamDemo(bool loaded, string zipPath) => Load(loaded, zipPath, EntryNameSteamDemo);

    private static void Load(bool loaded, string zipPath, string entryName)
    {
        Reset();
        if (!loaded)
            return;

        try
        {
            using var file = File.OpenRead(zipPath);
            using var zip = new ZipArchive(file, ZipArchiveMode.Read);
            var entries = zip.Entries.Where(entry => entry.FullName == entryName).ToArray();
            if (entries.Length == 1 && entries[0].Length <= MaxEntryBytes)
            {
                using var stream = entries[0].Open();
                using var reader = new StreamReader(stream, new UTF8Encoding(false, true));
                active = Parse(reader);
            }
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        catch (InvalidDataException) { }
        catch (FormatException) { }
        catch (DecoderFallbackException) { }
    }

    public static string Choice(string fallback, string id, string name, int index, string source)
    {
        return active.Choices.TryGetValue((id, name, index), out var translation)
            && translation.Source == source && translation.Value.Length > 0
            ? translation.Value : fallback;
    }

    public static string Ui(string source, string key)
    {
        return active.Ui.TryGetValue((key, source), out var translation) && translation.Length > 0
            ? translation : source;
    }

    public static string DisplayField(object owner, string source, string field)
    {
        if (owner is null || string.IsNullOrEmpty(source))
            return source;
        var type = owner.GetType();
        string? identity = field.StartsWith("node.", StringComparison.Ordinal)
            ? type.GetField("id")?.GetValue(owner) as string
            : type.GetProperty("name")?.GetValue(owner, null) as string;
        return string.IsNullOrEmpty(identity) ? source : Ui(source, field + "/" + identity);
    }

    public static string History(string source, Func<string, int, string?> getLine, string name, bool showSpeaker)
    {
        if (ReferenceEquals(active, Empty))
            return source;
        var originalPages = source.Split(new[] { "<page>" }, StringSplitOptions.None);
        var localizedPages = new List<string>(originalPages.Length);
        foreach (var original in originalPages)
        {
            if (string.IsNullOrWhiteSpace(original))
                continue;
            var localized = getLine(name, localizedPages.Count);
            if (localized is null)
                return source;
            int colon = localized.IndexOf(':');
            if (showSpeaker && colon > 0 && localized.IndexOf('<', 0, colon) < 0)
                localized = localized.Substring(colon + 1).Trim();
            if (string.IsNullOrWhiteSpace(localized))
                return source;
            localizedPages.Add(localized);
        }
        return localizedPages.Count > 0 ? string.Join("<page>", localizedPages) : source;
    }

    public static void Validate(TextReader reader) => Parse(reader);

    private static Table Parse(TextReader reader)
    {
        var table = new Table();
        int lineNumber = 0;
        while (reader.ReadLine() is string line)
        {
            lineNumber++;
            if (line.Length == 0 || line[0] == '#')
                continue;
            if (line.IndexOf('\0') >= 0)
                throw new FormatException($"Embedded NUL on line {lineNumber}.");

            var cells = line.Split('\t').Select(Unescape).ToArray();
            bool accepted = false;
            if (cells[0] == "choice" && cells.Length == 6
                && ValidKey(cells[1]) && ValidKey(cells[2])
                && int.TryParse(cells[3], NumberStyles.None, CultureInfo.InvariantCulture, out int index)
                && !string.IsNullOrWhiteSpace(cells[4]))
            {
                var key = (cells[1], cells[2], index);
                if (!table.Choices.ContainsKey(key))
                {
                    table.Choices.Add(key, (cells[4], cells[5]));
                    accepted = true;
                }
            }
            else if (cells[0] == "ui" && cells.Length == 4
                     && ValidKey(cells[1]) && cells[2].Length != 0)
            {
                var key = (cells[1], cells[2]);
                if (!table.Ui.ContainsKey(key))
                {
                    if (cells[3].Length > 0)
                        CheckFormat(cells[2], cells[3]);
                    table.Ui.Add(key, cells[3]);
                    accepted = true;
                }
            }
            if (!accepted)
                throw new FormatException($"Invalid or duplicate translation row on line {lineNumber}.");
        }
        return table;
    }

    private static void CheckFormat(string source, string replacement)
    {
        var originalSlots = FormatSlot.Matches(source).Cast<Match>().Select(m => m.Value).OrderBy(x => x).ToArray();
        if (originalSlots.Length == 0)
            return;

        var newSlots = FormatSlot.Matches(replacement).Cast<Match>().Select(m => m.Value).OrderBy(x => x);
        if (!originalSlots.SequenceEqual(newSlots, StringComparer.Ordinal))
            throw new FormatException("A UI translation changed the format placeholders.");

        // All supported formatting sites take at most three arguments.
        _ = string.Format(CultureInfo.InvariantCulture, replacement, 1, 2, 3);
    }

    private static bool ValidKey(string key)
    {
        return !string.IsNullOrWhiteSpace(key) && key.IndexOfAny(new[] { '\t', '\r', '\n' }) < 0;
    }

    private static string Unescape(string cell)
    {
        if (!cell.Contains("\\"))
            return cell;
        var decoded = new StringBuilder();
        for (int i = 0; i < cell.Length; i++)
        {
            if (cell[i] != '\\')
            {
                decoded.Append(cell[i]);
                continue;
            }
            if (++i == cell.Length)
                throw new FormatException("Incomplete TSV escape.");
            decoded.Append(cell[i] switch
            {
                't' => '\t', 'n' => '\n', 'r' => '\r', '\\' => '\\',
                _ => throw new FormatException("Unknown TSV escape."),
            });
        }
        return decoded.ToString();
    }

    private sealed class Table
    {
        public readonly Dictionary<(string, string, int), (string Source, string Value)> Choices = new();
        public readonly Dictionary<(string Key, string Source), string> Ui = new();
    }
}
