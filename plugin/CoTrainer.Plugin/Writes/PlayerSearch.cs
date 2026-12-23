// Adapted from MCPFM (MIT, Copyright (c) 2026 Leo Paradowski), see NOTICE.md.
using CoTrainer.Plugin.Data;
using FM.GamePlugin;
using SI.Core;
using SI.Interop;

namespace CoTrainer.Plugin.Writes;

// The only thing the plugin ever changes in the game: the filter of its player search, the way the search's own screen
// does. It takes one position and nothing else from the caller, so no request can make it send any other event.
//
// The user's own filter is gone afterwards: the game's way to bring it back left 6 of 24 players when tried, so nothing here
// pretends to. Whoever calls this has to say so first. The interest setting of the search stays as it is.
internal static class PlayerSearch
{
    private const string SearchPath = "HumanPersonSearch";
    private const string PositionRulePath = SearchPath + ".PersonFilter.FilterRulePlayerPosition";
    private const string QuickFilterPath = SearchPath + ".IsContextQuickFilterEnabled";
    private const string QuickFilterContext = "ID";

    // The list HumanPersonSearch stands for: 1 is the player search (2 the staff search).
    private static readonly ContextLiteral PlayerSearchType = new("Type", 1);

    // The game's flag for a player whose best position it is, or one of them.
    private const uint NaturalPosition = 1;

    // The flags of the search's quick filters: transfer-listed, listed for loan, out of contract and so on.
    private static readonly int[] QuickFilters = [1, 2, 4, 8, 16, 128, 256, 512, 1024, 2048, 4096, 8192, 16384];

    // GK, SW, DR, DL, DC, WBR, WBL, DM, MR, ML, MC, AMR, AML, AMC, ST: a position is one bit.
    private const int Positions = 15;

    // The game only takes a rule's events while the rule is bound, as its editor keeps it.
    private static readonly TimeSpan Hold = TimeSpan.FromMilliseconds(100);

    // One search at a time.
    private static readonly SemaphoreSlim Turn = new(1, 1);

    public static async Task<string> SearchAsync(uint positionMask, TimeSpan timeout)
    {
        if (positionMask == 0 || (positionMask & (positionMask - 1)) != 0 || positionMask >= 1u << Positions)
        {
            throw new ArgumentException("position is the game's bit of a single position, 1 (goalkeeper) to 16384 (striker).");
        }

        await Turn.WaitAsync();

        try
        {
            if (await IsMatchOnAsync(timeout))
            {
                throw new InvalidOperationException("A match is being played. Search again when it's over.");
            }

            // The filter's editor starts with this, too.
            await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterStoreFilter, null, timeout);
            await SendAsync(SearchPath, InteropEventIDs.EventFmxResetFilter, null, timeout);
            await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterEnabled, () => TypedValue.Create(true), timeout);
            await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterCompareFlag, () => TypedValue.Create(NaturalPosition), timeout);
            await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterValue, () => TypedValue.Create(positionMask), timeout);
            // With true the filter counts as it now stands, and the search runs.
            await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterRestoreFilter, () => TypedValue.Create(true), timeout);

            // Last, because right after the reset they may not be cleared yet.
            await ClearQuickFiltersAsync(timeout);
            return Json.Serialize(new Dictionary<string, object?> { ["position"] = positionMask });
        }
        finally
        {
            Turn.Release();
        }
    }

    // The game has a match among its roots while one is played, and gives its time only then.
    private static async Task<bool> IsMatchOnAsync(TimeSpan timeout)
    {
        var match = await MainThreadDispatcher.RunAsync(() =>
            GameBindings.FindChild(GameBindings.Get().m_root, "Match") is { } node && GameBindings.ValueOf(node) is { } value
                ? TypedValue.CreateCopyFrom(value)
                : null);

        if (match is null)
        {
            return false;
        }

        var time = await MainThreadDispatcher.RunAcrossFramesAsync(
            () => PropertyRequest.Start(match, ["MatchTime"], DataQueries.Contexts(new DataQuery(DataQueries.HumanRoot, [], WithHumanAndTeam: true), [])),
            request => request.IsComplete,
            request => request.FinishWithCaptures()[0],
            timeout);

        return time.Received && time.Value is not null;
    }

    private static async Task ClearQuickFiltersAsync(TimeSpan timeout)
    {
        foreach (var flag in await QuickFiltersOnAsync(timeout))
        {
            // Each event flips one.
            await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterToggleQuickFilter, () => TypedValue.Create(flag), timeout);
        }

        if ((await QuickFiltersOnAsync(timeout)).Count > 0)
        {
            throw new InvalidOperationException("The game kept some of the search's quick filters on.");
        }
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
