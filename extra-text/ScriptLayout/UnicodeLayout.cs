using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace Thrust.ScriptLayout;

// Windows 11 supplies ICU. The UTF-16 buffer stays pinned until the bidi or
// line-break object is closed because ICU retains the supplied pointer.
internal static unsafe class UnicodeLayout
{
    private const string Icu = "icu.dll";
    private const byte DefaultLeftToRight = 0xFE;

    public static void Mirror(char[] text, Action<int, char> replace)
    {
        Reorder(text, (start, end, paragraph) =>
        {
            for (int i = start; i < end; i++)
            {
                int mirrored = u_charMirror(text[i]);
                if (mirrored != text[i] && (ubidi_getLevelAt(paragraph.Handle, i - start) & 1) != 0)
                    replace(i, (char)mirrored);
            }
        });
    }

    public static void Reorder(char[] text, Action<int, int, Paragraph> visit)
    {
        var handle = ubidi_open();
        if (handle == IntPtr.Zero) throw new InvalidOperationException("Could not allocate ICU bidi state.");
        fixed (char* chars = text)
        {
            try
            {
                for (int start = 0; start < text.Length;)
                {
                    int end = start;
                    while (end < text.Length && text[end] != '\n' && text[end] != '\r' &&
                           text[end] != '\u2028' && text[end] != '\u2029') end++;
                    if (end > start)
                    {
                        int error = 0;
                        ubidi_setPara(handle, chars + start, end - start, DefaultLeftToRight, IntPtr.Zero, ref error);
                        Check(error);
                        if (ubidi_getDirection(handle) != 0) visit(start, end, new Paragraph(handle));
                    }
                    start = end + 1;
                }
            }
            finally { ubidi_close(handle); }
        }
    }

    public readonly struct Paragraph
    {
        public IntPtr Handle { get; }
        public Paragraph(IntPtr handle) => Handle = handle;

        public void Line(int first, int last, Action<int[], bool> position)
        {
            var line = ubidi_open();
            if (line == IntPtr.Zero) throw new InvalidOperationException("Could not allocate ICU line state.");
            try
            {
                int error = 0;
                ubidi_setLine(Handle, first, last, line, ref error);
                Check(error);
                var visual = new int[last - first];
                ubidi_getVisualMap(line, visual, ref error);
                Check(error);
                position(visual, (ubidi_getParaLevel(Handle) & 1) != 0);
            }
            finally { ubidi_close(line); }
        }
    }

    private static void Check(int error)
    {
        if (error > 0) throw new InvalidOperationException($"ICU layout error {error}.");
    }

    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern IntPtr ubidi_open();
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern void ubidi_close(IntPtr bidi);
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern void ubidi_setPara(IntPtr bidi, char* text, int length, byte paraLevel, IntPtr levels, ref int error);
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern byte ubidi_getParaLevel(IntPtr bidi);
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern byte ubidi_getLevelAt(IntPtr bidi, int offset);
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern int ubidi_getDirection(IntPtr bidi);
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern void ubidi_setLine(IntPtr paragraph, int start, int limit, IntPtr line, ref int error);
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern void ubidi_getVisualMap(IntPtr bidi, [Out] int[] visual, ref int error);
    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)] private static extern int u_charMirror(int codepoint);
}
