// Adapted from MCPFM (MIT, Copyright (c) 2026 Leo Paradowski), see NOTICE.md.
// Copyright (C) 2026 Henning Dillenberger. GNU GPL version 3, see LICENSE.
// Additional permission under GNU GPL version 3 section 7: see LICENSE-EXCEPTION.md.
using System.Text.RegularExpressions;

namespace CoTrainer.Plugin.Inspection;

// FM renders names and values as TextMeshPro-style rich text: <color=…><link="…">Name</link></color>. Bound string
// values carry their link differently, as \u0001<encoded link>\u0002Name\u0001.
internal static class RichText
{
    private static readonly Regex RecordLink = new("\u0001[^\u0001\u0002]*\u0002");

    public static string StripRecordLinks(string text)
    {
        return RecordLink.Replace(text, "").Replace("\u0001", "");
    }
}
