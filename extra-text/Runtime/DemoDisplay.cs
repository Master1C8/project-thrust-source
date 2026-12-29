using System.Collections;

namespace Thrust.ExtraText;

public static partial class ExtraText
{
    public static void SetDemoClockOptions(object dropdown, string twelveHour, string twentyFourHour)
    {
        if (dropdown == null)
            return;

        // The runtime assembly is also used by the Private installer and has no Unity dependency.
        var type = dropdown.GetType();
        if (!(type.GetProperty("options")?.GetValue(dropdown) is IList options) || options.Count != 2)
            return;

        var text = options[0].GetType().GetProperty("text");
        if (text == null)
            return;
        text.SetValue(options[0], twelveHour);
        text.SetValue(options[1], twentyFourHour);
        type.GetMethod("RefreshShownValue")?.Invoke(dropdown, null);
    }
}
