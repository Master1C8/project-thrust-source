using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace Thrust.Text;

internal static unsafe class UnicodeBreaks
{
    private const string Icu = "icu.dll";
    private const int LineIterator = 2;

    internal static List<int> LineBreaks(string text, string locale)
    {
        fixed (char* chars = text)
        {
            int error = 0;
            var iterator = ubrk_open(LineIterator, locale, chars, text.Length, ref error);
            try
            {
                if (error > 0 || iterator == IntPtr.Zero)
                    throw new InvalidOperationException($"ICU line-break error {error}.");
                var breaks = new List<int>();
                for (int offset = ubrk_next(iterator); offset > 0; offset = ubrk_next(iterator))
                    breaks.Add(offset);
                return breaks;
            }
            finally
            {
                if (iterator != IntPtr.Zero) ubrk_close(iterator);
            }
        }
    }

    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)]
    private static extern IntPtr ubrk_open(int type, [MarshalAs(UnmanagedType.LPStr)] string locale, char* text, int length, ref int error);

    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)]
    private static extern void ubrk_close(IntPtr iterator);

    [DllImport(Icu, CallingConvention = CallingConvention.Cdecl)]
    private static extern int ubrk_next(IntPtr iterator);
}
