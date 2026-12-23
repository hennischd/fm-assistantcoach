// Adapted from MCPFM (MIT, Copyright (c) 2026 Leo Paradowski), see NOTICE.md.
using CoTrainer.Plugin.Data;
using FM.GamePlugin;
using SI.Core;
using SI.Interop;

namespace CoTrainer.Plugin.Writes;

// The only thing the plugin ever changes in the game: the filter of its player search, the way the search's own screen
// does. It takes one position and nothing else from the caller, so no request can make it send any other event.
//
// Searching stores the filter's rules, clears it, asks for the position and starts the search. Restoring puts the stored
// rules back, and the quick filters as they were.
internal static class PlayerSearch
{
    private const string SearchPath = "HumanPersonSearch";
    private const string PositionRulePath = SearchPath + ".PersonFilter.FilterRulePlayerPosition";
    private const string QuickFilterPath = SearchPath + ".IsContextQuickFilterEnabled";
    private const string QuickFilterContext = "ID";

    // The list HumanPersonSearch stands for: 1 is the player search (2 the staff search).
    private static readonly ContextLiteral PlayerSearchType = new("Type", 1);

    // The game's flags: a player whose best position it is (or one of them), and one the scouts know well.
    private const uint NaturalPosition = 1;
    private const int WellKnown = 8192;

    // Every quick filter of the search: transfer-listed, listed for loan, out of contract and so on.
    private static readonly int[] QuickFilters = [1, 2, 4, 8, 16, 128, 256, 512, 1024, 2048, 4096, WellKnown, 16384];

    // Those that were on before the first search since the last restore.
    private static HashSet<int>? _before;

    // GK, SW, DR, DL, DC, WBR, WBL, DM, MR, ML, MC, AMR, AML, AMC, ST: a position is one bit.
    private const int Positions = 15;

    // The game only takes a rule's events while the rule is bound, as its editor keeps it.
    private static readonly TimeSpan Hold = TimeSpan.FromMilliseconds(100);

    // One search at a time: a second one in between would store the first one's filter as the user's.
    private static readonly SemaphoreSlim Turn = new(1, 1);

    public static async Task<string> SearchAsync(uint positionMask, bool wellKnown, TimeSpan timeout)
    {
        if (positionMask == 0 || (positionMask & (positionMask - 1)) != 0 || positionMask >= 1u << Positions)
        {
            throw new ArgumentException("position is the game's bit of a single position, 1 (goalkeeper) to 16384 (striker).");
        }

        await Turn.WaitAsync();

        try
        {
            // Only the first search since a restore finds the user's own filter.
            if (_before is null)
            {
                var on = await QuickFiltersOnAsync(timeout);
                await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterStoreFilter, null, timeout);
                _before = on;
            }

            try
            {
                await SendAsync(SearchPath, InteropEventIDs.EventFmxResetFilter, null, timeout);
                await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterEnabled, () => TypedValue.Create(true), timeout);
                await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterCompareFlag, () => TypedValue.Create(NaturalPosition), timeout);
                await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterValue, () => TypedValue.Create(positionMask), timeout);
                // With true the filter counts as it now stands, and the search runs.
                await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterRestoreFilter, () => TypedValue.Create(true), timeout);

                // Last, because sent right after the reset they could be cleared with the rest.
                var set = await SetQuickFiltersAsync(wellKnown ? [WellKnown] : [], timeout);
                return Json.Serialize(new Dictionary<string, object?> { ["position"] = positionMask, ["quickFilters"] = set });
            }
            catch
            {
                await PutBackAsync(timeout);
                throw;
            }
        }
        finally
        {
            Turn.Release();
        }
    }

    public static async Task<string> RestoreAsync(TimeSpan timeout)
    {
        await Turn.WaitAsync();

        try
        {
            if (_before is null)
            {
                throw new ArgumentException("There is no search to restore the filter after.");
            }

            return Json.Serialize(new Dictionary<string, object?> { ["restored"] = true, ["quickFilters"] = await PutBackAsync(timeout) });
        }
        finally
        {
            Turn.Release();
        }
    }

    private static async Task<List<int>> PutBackAsync(TimeSpan timeout)
    {
        await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterRestoreFilter, () => TypedValue.Create(false), timeout);
        var on = await SetQuickFiltersAsync(_before ?? [], timeout);
        _before = null;
        return on;
    }

    // Flips those that differ and gives back which are on then.
    private static async Task<List<int>> SetQuickFiltersAsync(HashSet<int> wanted, TimeSpan timeout)
    {
        var on = await QuickFiltersOnAsync(timeout);

        foreach (var flag in QuickFilters.Where(flag => on.Contains(flag) != wanted.Contains(flag)))
        {
            await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterToggleQuickFilter, () => TypedValue.Create(flag), timeout);
        }

        return (await QuickFiltersOnAsync(timeout)).OrderBy(flag => flag).ToList();
    }

    private static async Task<HashSet<int>> QuickFiltersOnAsync(TimeSpan timeout)
    {
        var requests = await MainThreadDispatcher.RunAcrossFramesAsync(
            () => PropertyRequest.StartAll(
                QuickFilters.Select(flag => (Human()!, (IReadOnlyList<RequestContext>)Contexts(new ContextLiteral(QuickFilterContext, flag)))).ToList(),
                [QuickFilterPath]),
            all => all.All(request => request.IsComplete),
            all => all.Select(request => request.FinishWithCaptures()[0]).ToList(),
            timeout);

        return requests.All(answer => answer.Value is bool)
            ? QuickFilters.Where((_, i) => requests[i].Value is true).ToHashSet()
            : throw new InvalidOperationException("The game didn't say which quick filters are on.");
    }

    // Binds the record, sends the event to it and keeps it bound for a moment.
    private static async Task SendAsync(string path, InteropEventIDs name, Func<TypedValue>? data, TimeSpan timeout)
    {
        var request = await MainThreadDispatcher.RunAsync(() => PropertyRequest.Start(
            Human(), [path], Contexts(), new Dictionary<string, PropertyCapture> { [path] = PropertyCapture.Value }));

        try
        {
            var deadline = System.DateTime.UtcNow + timeout;

            while (System.DateTime.UtcNow < deadline && !await MainThreadDispatcher.RunAsync(() => request.IsComplete))
            {
                await Task.Delay(50);
            }

            await MainThreadDispatcher.RunAsync(() =>
            {
                var target = TypedValueReader.AsReference(request.PathBindings[0].CapturedValue)
                    ?? throw new InvalidOperationException($"The game didn't send '{path}' in time.");

                Subsystem().SendEvent((uint)name, target, data?.Invoke());
                return true;
            });

            await Task.Delay(Hold);
        }
        finally
        {
            await MainThreadDispatcher.RunTeardownAsync(() =>
            {
                request.Dispose();
                return true;
            });
        }
    }

    private static TypedValue? Human()
    {
        return GameBindings.ValueOf(GameBindings.FindRoot(DataQueries.HumanRoot));
    }

    private static List<RequestContext> Contexts(params ContextLiteral[] more)
    {
        return DataQueries.Contexts(
            new DataQuery(DataQueries.HumanRoot, [], Contexts: [PlayerSearchType, .. more], WithHumanAndTeam: true), []);
    }

    // Passes events on to the native game.
    private static GameInteropSubsystem Subsystem()
    {
        var subsystems = GameSubsystems.s_subsystems
            ?? throw new InvalidOperationException("The game's subsystems aren't registered yet (still loading?).");

        for (var i = 0; i < subsystems.Count; i++)
        {
            if (subsystems[i]?.TryCast<GameInteropSubsystem>() is { } found)
            {
                return found;
            }
        }

        throw new InvalidOperationException("The game has no interop subsystem registered.");
    }
}
