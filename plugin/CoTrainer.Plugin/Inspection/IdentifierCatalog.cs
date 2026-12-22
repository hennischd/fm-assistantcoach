// Adapted from MCPFM (MIT, Copyright (c) 2026 Leo Paradowski), see NOTICE.md.
// Copyright (C) 2026 Henning Dillenberger. GNU GPL version 3, see LICENSE.
// Additional permission under GNU GPL version 3 section 7: see LICENSE-EXCEPTION.md.
using SI.Bindable.Reference.Core;

namespace CoTrainer.Plugin.Inspection;

// The game registers every bindable property, record type and context by id and name at startup.
internal static class IdentifierCatalog
{
    private static readonly Lazy<HashSet<string>> PropertyNames = new(() => Entries(PropertyIdentifierSet.Instance.m_idToInfo)
        .Select(e => e.Name)
        .ToHashSet(StringComparer.OrdinalIgnoreCase));

    // The names as JSON-ready data, capped: the property set alone runs to thousands.
    public static Dictionary<string, object?> Describe(string? set, string? filter)
    {
        const int maxShown = 500;

        var entries = set switch
        {
            "reference" => Entries(ReferenceIdentifierSet.Instance.m_idToInfo),
            "context" => Entries(ContextIdentifierSet.Instance.m_idToInfo),
            null or "" or "property" => Entries(PropertyIdentifierSet.Instance.m_idToInfo),
            _ => throw new ArgumentException($"set is property, reference or context, got '{set}'.")
        };

        var matching = entries
            .Where(e => string.IsNullOrWhiteSpace(filter) || e.Name.Contains(filter, StringComparison.OrdinalIgnoreCase))
            .Select(e => e.Name)
            .OrderBy(name => name, StringComparer.OrdinalIgnoreCase)
            .ToList();

        return new Dictionary<string, object?>
        {
            ["total"] = entries.Count,
            ["matching"] = matching.Count,
            ["names"] = matching.Take(maxShown).ToList()
        };
    }

    public static string PropertyName(uint id)
    {
        return PropertyIdentifierSet.Instance.HasID(id) ? PropertyIdentifierSet.Instance.GetInfo(id).Name : $"#{id}";
    }

    public static string ReferenceName(uint id)
    {
        return ReferenceIdentifierSet.Instance.HasID(id) ? ReferenceIdentifierSet.Instance.GetInfo(id).Name : $"#{id}";
    }

    public static string ContextName(uint id)
    {
        return ContextIdentifierSet.Instance.HasID(id) ? ContextIdentifierSet.Instance.GetInfo(id).Name : $"#{id}";
    }

    // Ids inside a reference may come from any of the sets.
    public static string NameOf(uint id)
    {
        return TryNameOf(id) ?? $"#{id}";
    }

    // Values like a team instruction's option are ids into these sets too (e.g. "MuchHigherTempo"); null if unknown.
    public static string? TryNameOf(uint id)
    {
        if (ReferenceIdentifierSet.Instance.HasID(id))
        {
            return ReferenceIdentifierSet.Instance.GetInfo(id).Name;
        }

        if (PropertyIdentifierSet.Instance.HasID(id))
        {
            return PropertyIdentifierSet.Instance.GetInfo(id).Name;
        }

        return ContextIdentifierSet.Instance.HasID(id) ? ContextIdentifierSet.Instance.GetInfo(id).Name : null;
    }

    public static Dictionary<string, string?> NamesOf(string? ids)
    {
        var names = new Dictionary<string, string?>();

        foreach (var text in (ids ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            names[text] = uint.TryParse(text, out var id) ? TryNameOf(id) : null;
        }

        return names;
    }

    public static bool IsProperty(string name)
    {
        return PropertyNames.Value.Contains(name);
    }

    private static List<(uint Id, string Name)> Entries<TInfo>(Il2CppSystem.Collections.Generic.Dictionary<uint, TInfo> map)
        where TInfo : IdentifierInfo
    {
        var entries = new List<(uint Id, string Name)>();

        foreach (var pair in map)
        {
            entries.Add((pair.Key, pair.Value.Name));
        }

        return entries.OrderBy(e => e.Id).ToList();
    }
}
