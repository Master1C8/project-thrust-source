using System;
using System.Linq;
using System.Runtime.CompilerServices;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Object = UnityEngine.Object;

namespace Thrust.ScriptLayout;

public static partial class InterfaceLayout
{
    private static readonly ConditionalWeakTable<Component, ContactCard> ContactCards = new();
    private static readonly ConditionalWeakTable<TMP_Text, TextState> SaveLabels = new();
    private static readonly ConditionalWeakTable<TMP_Text, TextState> HistoryTitles = new();
    private static readonly ConditionalWeakTable<TMP_Text, TextState> MenuLabels = new();
    private static readonly ConditionalWeakTable<TMP_Dropdown, ClockOptions> ClockLabels = new();
    private static readonly string[] PauseLabels = { "QSBut", "LoadBut", "SettingsBut", "MainBut" };

    public static void Contact(Component controller, string locale)
    {
        bool? rightToLeft = locale switch
        {
            "ar" or "fa" or "he" => true,
            "ru" or "th" => false,
            _ => null,
        };
        if (ContactCards.TryGetValue(controller, out var card))
        {
            card.Show(rightToLeft);
            return;
        }
        if (rightToLeft.HasValue && ContactCard.Create(controller) is ContactCard created)
        {
            ContactCards.Add(controller, created);
            created.Show(rightToLeft);
        }
    }

    public static void History(GameObject background)
    {
        if (!background.activeInHierarchy || !(background.transform is RectTransform panel)) return;
        var title = panel.Find("LogTitle")?.GetComponent<TMP_Text>();
        if (title is null || !title || !(title.canvas.rootCanvas.transform is RectTransform canvas)) return;

        var state = HistoryTitles.GetValue(title, text => new TextState(text));
        state.RestoreRect();
        var rect = title.rectTransform;
        var viewport = Bounds(canvas, panel);
        var field = Bounds(rect, panel);
        float top = Math.Min(panel.rect.yMax, viewport.yMax) - title.fontSize * .35f;
        if (field.yMax > top)
        {
            var delta = panel.TransformVector(Vector3.down * (field.yMax - top));
            rect.position += delta;
        }
    }

    public static void NewSave(TMP_Text label, Button button, RawImage thumbnail)
    {
        var state = SaveLabels.GetValue(label, text => new TextState(text));
        state.Restore();
        // The empty slot artwork has an English caption baked into its texture.
        // SetSlot assigns the actual thumbnail when a save occupies the slot.
        thumbnail.texture = Texture2D.grayTexture;
        var reference = (RectTransform)button.transform;
        var rect = reference.rect;
        float inset = Math.Min(rect.width, rect.height) * .08f;
        Place(label.rectTransform, reference, Rect.MinMaxRect(
            rect.xMin + inset, rect.yMin + inset, rect.xMax - inset, rect.yMax - inset));
        label.margin = Vector4.zero;
        label.alignment = TextAlignmentOptions.Center;
        label.fontSize = Math.Max(label.fontSize, label.rectTransform.rect.height * .28f);
        Fit(label);
    }

    public static void ExistingSave(TMP_Text label)
    {
        if (SaveLabels.TryGetValue(label, out var state)) state.Restore();
    }

    public static void Menus(Func<string, string>? translate, string? locale)
    {
        bool compact = translate is not null && locale is ("ru" or "hi" or "th");
        foreach (var dropdown in Object.FindObjectsByType<TMP_Dropdown>(
                     FindObjectsInactive.Include, FindObjectsSortMode.None))
        {
            if (dropdown.name == "LanguageDropdown" && dropdown.transform.parent?.name == "LanguageSelect")
            {
                if (dropdown.options.Count > 0)
                {
                    const string source = "English (Default)";
                    dropdown.options[0].text = translate?.Invoke(source) ?? source;
                    dropdown.RefreshShownValue();
                }
                continue;
            }
            if (dropdown.name != "timeDropdown" || dropdown.transform.parent?.name != "TimeFormatSelect")
                continue;
            var options = dropdown.options;
            var original = ClockLabels.GetValue(dropdown, _ => new ClockOptions(
                options.Select(option => option.text).ToArray()));
            if (original.Labels.Length != options.Count) continue;
            for (int index = 0; index < options.Count; index++)
            {
                string source = original.Labels[index];
                options[index].text = translate?.Invoke(source) ?? source;
            }
            SizeMenuLabel(dropdown.captionText, compact);
            SizeMenuLabel(dropdown.itemText, compact);
            dropdown.RefreshShownValue();
        }

        foreach (var canvas in Object.FindObjectsByType<Canvas>(FindObjectsInactive.Include, FindObjectsSortMode.None))
        {
            if (canvas.name == "GameCanvas" && canvas.transform.Find("MainMenu/MenuButtons") is Transform titleButtons)
            {
                foreach (Transform child in titleButtons)
                    FitButtonLabel(child.GetComponent<Button>(), translate is not null, preserveScale: true);
            }
            if (canvas.name != "MenuCanvas") continue;
            var buttons = canvas.transform.Find("SideBar/Buttons");
            if (!buttons) continue;
            foreach (var name in PauseLabels)
                SizeMenuLabel(buttons!.Find($"{name}/Text (TMP)")?.GetComponent<TMP_Text>(), compact);
        }
    }

    private static void SizeMenuLabel(TMP_Text? label, bool compact)
    {
        if (!label) return;
        if (compact)
        {
            MenuLabels.GetValue(label!, text => new TextState(text)).RestoreStyle();
            label!.textWrappingMode = TextWrappingModes.NoWrap;
            Fit(label);
        }
        else if (MenuLabels.TryGetValue(label!, out var state))
        {
            state.RestoreStyle();
            MenuLabels.Remove(label!);
        }
    }

    private sealed class ClockOptions
    {
        internal ClockOptions(string[] labels) => Labels = labels;
        internal string[] Labels { get; }
    }

    private static Rect Bounds(RectTransform element, RectTransform reference)
    {
        var corners = new Vector3[4];
        element.GetWorldCorners(corners);
        var start = reference.InverseTransformPoint(corners[0]);
        var end = reference.InverseTransformPoint(corners[2]);
        return Rect.MinMaxRect(Math.Min(start.x, end.x), Math.Min(start.y, end.y),
            Math.Max(start.x, end.x), Math.Max(start.y, end.y));
    }

    private static void Place(RectTransform element, RectTransform reference, Rect target)
    {
        var parent = (RectTransform)element.parent;
        Vector2 start = parent.InverseTransformPoint(reference.TransformPoint(target.min));
        Vector2 end = parent.InverseTransformPoint(reference.TransformPoint(target.max));
        element.anchorMin = element.anchorMax = parent.pivot;
        element.pivot = new Vector2(.5f, .5f);
        element.sizeDelta = end - start;
        element.anchoredPosition = (start + end) * .5f;
    }

    private static void Fit(TMP_Text label)
    {
        label.fontSizeMax = label.fontSize;
        label.fontSizeMin = label.fontSize * .62f;
        label.enableAutoSizing = true;
    }

    private sealed class TextState
    {
        private readonly TMP_Text text;
        private readonly Transform parent;
        private readonly int sibling;
        private readonly Vector2 min, max, pivot, size, position;
        private readonly Vector3 scale;
        private readonly Vector4 margin;
        private readonly TextAlignmentOptions alignment;
        private readonly TextOverflowModes overflow;
        private readonly float fontSize, fontSizeMin, fontSizeMax;
        private readonly bool autoSizing;
        private readonly TextWrappingModes wrapping;

        internal TextState(TMP_Text text)
        {
            this.text = text;
            var rect = text.rectTransform;
            (parent, sibling) = (rect.parent, rect.GetSiblingIndex());
            (min, max, pivot, size, position, scale) = (rect.anchorMin, rect.anchorMax, rect.pivot,
                rect.sizeDelta, rect.anchoredPosition, rect.localScale);
            margin = text.margin;
            (alignment, overflow, fontSize, fontSizeMin, fontSizeMax, autoSizing, wrapping) =
                (text.alignment, text.overflowMode, text.fontSize, text.fontSizeMin, text.fontSizeMax,
                    text.enableAutoSizing, text.textWrappingMode);
        }

        internal void RestoreRect()
        {
            var rect = text.rectTransform;
            if (rect.parent != parent)
            {
                rect.SetParent(parent, false);
                rect.SetSiblingIndex(sibling);
            }
            (rect.anchorMin, rect.anchorMax, rect.pivot, rect.sizeDelta, rect.anchoredPosition, rect.localScale) =
                (min, max, pivot, size, position, scale);
        }

        internal void Restore()
        {
            RestoreRect();
            RestoreStyle();
        }

        internal void RestoreStyle()
        {
            text.margin = margin;
            (text.alignment, text.overflowMode, text.fontSize, text.fontSizeMin, text.fontSizeMax,
                text.enableAutoSizing, text.textWrappingMode) =
                (alignment, overflow, fontSize, fontSizeMin, fontSizeMax, autoSizing, wrapping);
        }
    }

    private sealed class ContactCard
    {
        private static readonly string[] StatNames = { "Age", "Height", "Weight", "Race" };
        private static readonly string[] BodyPaths = {
            "Text_BioLabel", "Text_BioLabel/Text_BioContent",
            "Text_HintLabel", "Text_HintLabel/Text_HintContent",
        };
        private readonly RectTransform root;
        private readonly TMP_Text name;
        private readonly (TMP_Text Label, TMP_Text Value)[] stats;
        private readonly TMP_Text[] body;
        private readonly TextState[] original;
        private ScrollRect? scroll;
        private bool? rightToLeft;

        private ContactCard(RectTransform root, TMP_Text name, (TMP_Text, TMP_Text)[] stats, TMP_Text[] body)
        {
            this.root = root;
            this.name = name;
            this.stats = stats;
            this.body = body;
            original = new[] { name }.Concat(stats.SelectMany(pair => new[] { pair.Item1, pair.Item2 }))
                .Concat(body).Select(text => new TextState(text)).ToArray();
        }

        internal static ContactCard? Create(Component controller)
        {
            if (!(controller.transform is RectTransform root)) return null;
            TMP_Text? Find(string path) => root.Find(path)?.GetComponent<TMP_Text>();
            var name = Find("Text_Name");
            var stats = StatNames.Select(field => (Find($"Text_{field}Label"),
                Find($"Text_{field}Label/Text_{field}Content"))).ToArray();
            var body = BodyPaths.Select(Find).ToArray();
            if (!name || stats.Any(pair => !pair.Item1 || !pair.Item2) || body.Any(text => !text))
            {
                Debug.LogWarning("THRUST contact layout: expected contact card fields are missing.");
                return null;
            }
            return new ContactCard(root, name!, stats.Select(pair => (pair.Item1!, pair.Item2!)).ToArray(),
                body.Select(text => text!).ToArray());
        }

        internal void Show(bool? direction)
        {
            if (rightToLeft != direction)
            {
                if (rightToLeft.HasValue && scroll)
                {
                    foreach (var state in original) state.Restore();
                    scroll!.gameObject.SetActive(false);
                }
                rightToLeft = direction;
                if (direction is bool rtl) Arrange(rtl);
            }
            if (!direction.HasValue) return;

            scroll!.StopMovement();
            LayoutRebuilder.ForceRebuildLayoutImmediate(scroll.content);
            scroll.verticalNormalizedPosition = 1;
        }

        private void Arrange(bool rtl)
        {
            var readingWidth = Bounds(body[1].rectTransform, root);
            float left = readingWidth.xMin + readingWidth.width * .38f;
            float split = readingWidth.xMin + readingWidth.width * (rtl ? .72f : .625f);
            float right = readingWidth.xMax;
            float gap = readingWidth.width * .025f;
            var alignment = rtl ? TextAlignmentOptions.MidlineRight : TextAlignmentOptions.MidlineLeft;
            var nameRow = Bounds(name.rectTransform, root);
            Cell(name, left, right, nameRow, alignment);
            foreach (var pair in stats)
            {
                var row = Bounds(pair.Label.rectTransform, root);
                // Place the parent label first because the value's transform is nested under it.
                if (rtl)
                {
                    Cell(pair.Label, split + gap, right, row, alignment);
                    Cell(pair.Value, left, split - gap, row, alignment);
                }
                else
                {
                    Cell(pair.Label, left, split - gap, row, alignment);
                    Cell(pair.Value, split + gap, right, row, alignment);
                }
            }

            var heading = Bounds(body[0].rectTransform, root);
            var notes = Bounds(body[3].rectTransform, root);
            var canvas = Bounds((RectTransform)body[0].canvas.rootCanvas.transform, root);
            var region = Rect.MinMaxRect(readingWidth.xMin, Math.Max(canvas.yMin + gap, notes.yMin - notes.height * 1.8f),
                right, heading.yMax);
            var scrollView = scroll ? scroll! : CreateScroll();
            Place((RectTransform)scrollView.transform, root, region);
            scrollView.gameObject.SetActive(true);
            foreach (var text in body)
            {
                text.transform.SetParent(scrollView.content, false);
                text.transform.localScale = Vector3.one;
                text.enableAutoSizing = false;
                text.fontSize *= .84f;
                text.alignment = rtl ? TextAlignmentOptions.TopRight : TextAlignmentOptions.TopLeft;
                text.textWrappingMode = TextWrappingModes.Normal;
                text.overflowMode = TextOverflowModes.Overflow;
            }
        }

        private void Cell(TMP_Text text, float left, float right, Rect row, TextAlignmentOptions alignment)
        {
            Place(text.rectTransform, root, Rect.MinMaxRect(left, row.yMin, right, row.yMax));
            text.alignment = alignment;
            text.textWrappingMode = TextWrappingModes.NoWrap;
            text.overflowMode = TextOverflowModes.Overflow;
            Fit(text);
        }

        private ScrollRect CreateScroll()
        {
            var view = new GameObject("Scrollable contact biography and notes", typeof(RectTransform), typeof(Image),
                typeof(RectMask2D), typeof(ScrollRect));
            view.transform.SetParent(root, false);
            view.GetComponent<Image>().color = Color.clear;
            var content = new GameObject("Text", typeof(RectTransform), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            var rect = (RectTransform)content.transform;
            rect.SetParent(view.transform, false);
            rect.anchorMin = new Vector2(0, 1);
            rect.anchorMax = new Vector2(1, 1);
            rect.pivot = new Vector2(.5f, 1);
            rect.sizeDelta = rect.anchoredPosition = Vector2.zero;
            var layout = content.GetComponent<VerticalLayoutGroup>();
            layout.padding = new RectOffset(8, 8, 4, 8);
            layout.spacing = 5;
            layout.childControlWidth = layout.childControlHeight = true;
            layout.childForceExpandHeight = false;
            content.GetComponent<ContentSizeFitter>().verticalFit = ContentSizeFitter.FitMode.PreferredSize;
            var result = view.GetComponent<ScrollRect>();
            result.viewport = (RectTransform)view.transform;
            result.content = rect;
            result.horizontal = false;
            result.movementType = ScrollRect.MovementType.Clamped;
            result.scrollSensitivity = 28;
            scroll = result;
            return result;
        }
    }
}
