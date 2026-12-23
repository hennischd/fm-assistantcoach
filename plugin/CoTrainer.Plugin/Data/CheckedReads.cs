using System.Text.Json;
using System.Text.RegularExpressions;

namespace CoTrainer.Plugin.Data;

// The reads known to leave the game as it was. Some others don't, although they only read: a person search changed the
// search screen, and another club's team passed as "team" probably turned the manager's team into that club's. So
// anything that isn't on the list (reads.json, shared with the Python server) is refused before it reaches the game.
internal sealed class CheckedReads
{
    private static readonly Regex Selector = new(@"\[(UniqueId=)?\d+\]", RegexOptions.CultureInvariant);

    private readonly HashSet<string> _contexts;
    private readonly HashSet<string> _references;
    private readonly HashSet<string> _ranges;
    private readonly Dictionary<string, HashSet<string>> _required;
    private readonly Dictionary<string, HashSet<string>> _reads;

    private CheckedReads(JsonElement list)
    {
        _contexts = Names(list.GetProperty("contexts"));
        _references = Names(list.GetProperty("references"));
        _ranges = Names(list.GetProperty("ranges"));
        _required = list.GetProperty("required").EnumerateObject().ToDictionary(place => place.Name, place => Names(place.Value));
        _reads = list.GetProperty("reads").EnumerateObject().ToDictionary(place => place.Name, place => Names(place.Value));
    }

    public static CheckedReads Load()
    {
        using var stream = typeof(CheckedReads).Assembly.GetManifestResourceStream("reads.json")
            ?? throw new InvalidOperationException("The plugin was built without its list of checked reads.");
        using var document = JsonDocument.Parse(stream);
        return new CheckedReads(document.RootElement);
    }

    // Throws unless every part of the query is on the list.
    public void Require(DataQuery query)
    {
        if (query.ItemAs is not null || (query.BasePath is not null && query.ListPath is not null))
        {
            throw Refused("passing list items as a context, or base and list together");
        }

        // Which of two values the game takes isn't known, so a required one could be overruled.
        var names = (query.Contexts ?? []).Select(c => c.Name).Concat((query.ContextPaths ?? []).Select(c => c.Name));

        if (names.GroupBy(name => name, StringComparer.Ordinal).FirstOrDefault(same => same.Count() > 1) is { } twice)
        {
            throw Refused($"{twice.Key} given twice");
        }

        var path = query.BasePath ?? query.ListPath;
        var place = path is null ? query.Root : $"{query.Root}/{Selector.Replace(path, "[]")}";

        if (!_reads.TryGetValue(place, out var properties))
        {
            throw Refused(place);
        }

        var contexts = (query.Contexts ?? []).Select(Written).ToHashSet();

        // One of these has to be there, and no other place may be read with them. Without its type, the person search would
        // read whichever list the game takes by itself.
        if (_required.TryGetValue(place, out var required) && !required.Overlaps(contexts))
        {
            throw Refused($"{place} without {string.Join(" or ", required)}");
        }

        Require(query.Paths, properties);
        // A context is on the list with any value (Name) or with a single one (Name:value).
        Require((query.Contexts ?? []).Select(c => _contexts.Contains(c.Name) ? c.Name : Written(c)),
            required is null ? _contexts : [.. _contexts, .. required]);
        Require((query.ContextPaths ?? []).Select(c =>
            $"{(c.AsList ? "list " : "")}{c.Name}:{(c.Root is null ? "" : c.Root + "/")}{Selector.Replace(c.Path, "[]")}"), _references);

        if (query.Each is { } each)
        {
            Require([$"{each.Name}:{each.From}:{each.To}"], _ranges);
        }
    }

    // As the list writes it: C# would make "True" of a true.
    private static string Written(ContextLiteral context)
    {
        return $"{context.Name}:{(context.Value is bool flag ? (flag ? "true" : "false") : context.Value)}";
    }

    private static void Require(IEnumerable<string> asked, HashSet<string> known)
    {
        if (asked.FirstOrDefault(name => !known.Contains(name)) is { } unknown)
        {
            throw Refused(unknown);
        }
    }

    private static ArgumentException Refused(string what)
    {
        return new ArgumentException($"Not on the list of checked reads: {what}. Unchecked reads can change the game's state.");
    }

    private static HashSet<string> Names(JsonElement names)
    {
        return names.EnumerateArray().Select(name => name.GetString()!).ToHashSet(StringComparer.Ordinal);
    }
}
