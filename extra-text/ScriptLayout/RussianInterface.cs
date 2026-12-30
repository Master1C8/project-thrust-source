using System;
using System.Runtime.CompilerServices;
using System.Text.RegularExpressions;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace Thrust.ScriptLayout;

public static partial class InterfaceLayout
{
    private static readonly ConditionalWeakTable<TMP_Text, TextState> ActionLabels = new();
    private static readonly ConditionalWeakTable<GameObject, object> HiddenPlannerButtons = new();
    private static readonly Regex SaveName = new(
        @"(?<![\p{L}\p{N}_])(?:(?:Save (?<slot>[0-9]{3,}))|(?<auto>AutoSave))(?<separator> - |\s+)Day (?<day>[0-9]+)(?=(?: - |\s+)[0-9]{4}-[0-9]{2}-[0-9]{2}\b)",
        RegexOptions.CultureInvariant);

    public static string RussianSaveCaption(string caption) => SaveName.Replace(caption, match =>
    {
        string title = match.Groups["auto"].Success ? "Автосохранение" : $"Сохранение {match.Groups["slot"].Value}";
        return $"{title}{match.Groups["separator"].Value}День {match.Groups["day"].Value}";
    });

    public static void SaveCaption(TMP_Text label, string? locale)
    {
        if (label && locale == "ru") label.text = RussianSaveCaption(label.text);
    }

    public static void SaveNotice(TMP_Text label, string? locale)
    {
        if (!label || locale != "ru") return;
        string original = label.text;
        string caption = RussianSaveCaption(original);
        if (caption == original) return;
        foreach (var (before, after) in new[] { ("Сохранено в ", "Сохранено: "), ("Загружено из ", "Загружено: ") })
        {
            if (!caption.StartsWith(before, StringComparison.Ordinal)) continue;
            label.text = after + caption.Substring(before.Length).Replace(" - ", " — ");
            return;
        }
        label.text = caption;
    }

    public static void Confirmation(TMP_Text prompt, Button confirm, Button cancel, string? locale)
    {
        SaveCaption(prompt, locale);
        FitButtonLabel(confirm, locale == "ru");
        FitButtonLabel(cancel, locale == "ru");
    }

    private static void FitButtonLabel(Button? button, bool fit, bool preserveScale = false)
    {
        if (!button || button!.transform is not RectTransform control) return;
        var label = button.GetComponentInChildren<TMP_Text>(true);
        if (!label) return;
        if (fit)
        {
            var state = ActionLabels.GetValue(label, text => new TextState(text));
            state.Restore();
            var labelRect = label.rectTransform;
            if (!preserveScale) labelRect.localScale = Vector3.one;
            var bounds = control.rect;
            Place(labelRect, control, Rect.MinMaxRect(
                bounds.xMin + 7f, bounds.yMin + 3f, bounds.xMax - 7f, bounds.yMax - 3f));
            if (preserveScale)
            {
                // The title uses vertically stretched lettering. Fit its local text box to
                // the inset in parent space while retaining the stock glyph proportions.
                var scale = labelRect.localScale;
                var size = labelRect.sizeDelta;
                labelRect.sizeDelta = new Vector2(size.x / Mathf.Abs(scale.x), size.y / Mathf.Abs(scale.y));
            }
            label.margin = Vector4.zero;
            label.alignment = TextAlignmentOptions.Center;
            label.textWrappingMode = TextWrappingModes.NoWrap;
            Fit(label);
        }
        else if (ActionLabels.TryGetValue(label, out var state))
        {
            state.Restore();
            ActionLabels.Remove(label);
        }
    }

    public static void RussianMinigame(Scene scene, Func<string, string> translate, string? locale)
    {
        if (locale != "ru" || !scene.IsValid() || !scene.isLoaded) return;
        foreach (var root in scene.GetRootGameObjects())
        {
            if (root.name != "MinigameCanvas") continue;
            var panel = root.transform;
            if (scene.name == "GeneRepairMinigame")
            {
                TranslateLabel(panel, "SkipButton/Label", translate, "Auto-Sequence");
                FitButtonLabel(panel.Find("SkipButton")?.GetComponent<Button>(), true);
                foreach (var name in new[] { "RemainingText", "RequiredText", "ScoreText" })
                {
                    var label = panel.Find($"ScoreText/{name}")?.GetComponent<TMP_Text>();
                    if (!label) continue;
                    label!.textWrappingMode = TextWrappingModes.NoWrap;
                    label.fontSizeMax = label.fontSize;
                    label.fontSizeMin = label.fontSize * .45f;
                    label.enableAutoSizing = true;
                }
            }
            else if (scene.name == "CardioMinigame")
            {
                TranslateLabel(panel, "Text (TMP)", translate, "STOP");
                TranslateLabel(panel, "Instructions/Keeptxt", translate, "Keep the Pace!");
                TranslateLabel(panel, "Instructions/Ortext", translate, "Or");
            }
        }
    }

    private static void TranslateLabel(Transform panel, string path, Func<string, string> translate, string source)
    {
        var label = panel.Find(path)?.GetComponent<TMP_Text>();
        if (label && label!.text == source) label.text = translate(source);
    }

    public static void UnavailablePlanner(Component? phone, string? locale)
    {
        if (!phone) return;
        var button = phone!.GetComponentsInChildren<Button>(true);
        foreach (var candidate in button)
        {
            if (candidate.name != "PlannerButton" || candidate.transform.parent?.name != "HomeGroup") continue;
            var control = candidate.gameObject;
            if (locale == "ru" && control.activeSelf)
            {
                HiddenPlannerButtons.GetValue(control, _ => new object());
                control.SetActive(false);
            }
            else if (locale != "ru" && HiddenPlannerButtons.Remove(control))
            {
                control.SetActive(true);
            }
        }
    }
}
