// Adapted from MCPFM (MIT, Copyright (c) 2026 Leo Paradowski), see NOTICE.md.
// Copyright (C) 2026 Henning Dillenberger. GNU GPL version 3, see LICENSE.
// Additional permission under GNU GPL version 3 section 7: see LICENSE-EXCEPTION.md.
using System.Text.Json;

namespace CoTrainer.Plugin.Data;

internal static class Json
{
    private static readonly JsonSerializerOptions Indented = new() { WriteIndented = true };

    public static string Serialize(object? value)
    {
        return JsonSerializer.Serialize(value, Indented);
    }

    public static string Compact(object? value)
    {
        return JsonSerializer.Serialize(value);
    }
}
