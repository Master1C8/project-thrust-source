using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Thrust.Text;

namespace Thrust.ExtraText;

public static partial class ExtraText
{
    private static readonly Lazy<Dictionary<string, string[]>> Weekdays = new(ReadWeekdays);

    public static string Weekday(int gameDay, string? locale)
    {
        if ((uint)gameDay >= 7)
            return gameDay.ToString(CultureInfo.InvariantCulture);
        var labels = Weekdays.Value;
        return (locale != null && labels.TryGetValue(locale, out var local) ? local : labels["en"])[gameDay];
    }

    private static Dictionary<string, string[]> ReadWeekdays()
    {
        using var stream = typeof(ExtraText).Assembly.GetManifestResourceStream("weekdays.tsv")
            ?? throw new InvalidDataException("Missing weekday labels.");
        using var reader = new StreamReader(stream, new UTF8Encoding(false, true));
        var labels = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase);
        while (reader.ReadLine() is string row)
        {
            var cells = row.Split('\t');
            if (cells.Length != 8 || Array.Exists(cells, string.IsNullOrWhiteSpace))
                throw new InvalidDataException("Invalid weekday row.");
            labels.Add(cells[0], cells.Skip(1).ToArray());
        }
        return labels;
    }

    public static List<string>? WrapEastAsian(string raw, Func<string, float> measure, float width, string? locale)
    {
        string? rules = locale?.ToLowerInvariant() switch
        {
            "ja" => "ja",
            "zh" or "zh-tw" => "zh",
            _ => null,
        };
        if (rules == null || string.IsNullOrEmpty(raw) || width <= 0 ||
            !raw.Any(ch => ch >= '\u3000' && ch <= '\u9fff'))
            return null;

        try
        {
            var result = new List<string>();
            foreach (string paragraph in raw.Split('\n'))
                WrapParagraph(paragraph, measure, width, rules, result);
            return result;
        }
        catch (DllNotFoundException) { return null; }
        catch (EntryPointNotFoundException) { return null; }
    }

    private static void WrapParagraph(string raw, Func<string, float> measure, float width,
                                      string rules, List<string> lines)
    {
        var visible = new StringBuilder(raw.Length);
        var rawEnds = new List<int>(raw.Length + 1) { 0 };
        int tagEnd = -1;
        for (int i = 0; i < raw.Length; i++)
        {
            if (raw[i] == '<') tagEnd = raw.IndexOf('>', i + 1);
            if (tagEnd >= i || raw[i] == '^') continue;
            visible.Append(raw[i]);
            rawEnds.Add(i + 1);
        }
        string plain = visible.ToString();
        if (plain.Length == 0 || measure(plain) <= width)
        {
            lines.Add(raw);
            return;
        }

        // Map legal Unicode break positions back onto the original text. This
        // keeps rich-text tags and gameplay commands intact for the native pager.
        var boundaries = UnicodeBreaks.LineBreaks(plain, rules);
        int start = 0, lastFit = 0;
        foreach (int end in boundaries)
        {
            if (measure(plain.Substring(start, end - start)) > width && lastFit > start)
            {
                lines.Add(raw.Substring(rawEnds[start], rawEnds[lastFit] - rawEnds[start]));
                start = lastFit;
            }
            lastFit = end;
        }
        lines.Add(raw.Substring(rawEnds[start]));
    }
}
