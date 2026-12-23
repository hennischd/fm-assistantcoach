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
// rules back.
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
            await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterStoreFilter, null, timeout);

            try
            {
                await SendAsync(SearchPath, InteropEventIDs.EventFmxResetFilter, null, timeout);
                await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterEnabled, () => TypedValue.Create(true), timeout);
                await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterCompareFlag, () => TypedValue.Create(NaturalPosition), timeout);
                await SendAsync(PositionRulePath, InteropEventIDs.EventFmxSelectFilterValue, () => TypedValue.Create(positionMask), timeout);
                // With true the filter counts as it now stands, and the search runs.
                await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterRestoreFilter, () => TypedValue.Create(true), timeout);

                // Last, because sent right after the reset it could be cleared with the rest. Each event flips it.
                if (await IsWellKnownOnAsync(timeout) != wellKnown)
                {
                    await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterToggleQuickFilter, () => TypedValue.Create(WellKnown), timeout);
                }
            }
            catch
            {
                await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterRestoreFilter, () => TypedValue.Create(false), timeout);
                throw;
            }

            return Json.Serialize(new Dictionary<string, object?> { ["position"] = positionMask, ["wellKnown"] = await IsWellKnownOnAsync(timeout) });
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
            await SendAsync(SearchPath, InteropEventIDs.EventFmxFilterRestoreFilter, () => TypedValue.Create(false), timeout);
            return Json.Serialize(new Dictionary<string, object?> { ["restored"] = true });
        }
        finally
        {
            Turn.Release();
        }
    }

    private static async Task<bool> IsWellKnownOnAsync(TimeSpan timeout)
    {
        var binding = await MainThreadDispatcher.RunAcrossFramesAsync(
            () => PropertyRequest.Start(Human(), [QuickFilterPath], Contexts(new ContextLiteral(QuickFilterContext, WellKnown))),
            request => request.IsComplete,
            request => request.FinishWithCaptures()[0],
            timeout);

        return binding.Value as bool? ?? throw new InvalidOperationException("The game didn't say which quick filters are on.");
    }

    // Binds the record, sends the event to it and keeps it bound for a moment.
    private static async Task SendAsync(string path, InteropEventIDs name, Func<TypedValue>? data, TimeSpan timeout)
    {
        var request = await MainThreadDispatcher.RunAsync(() => PropertyRequest.Start(
            Human(), [path], Contexts(), new Dictionary<string, PropertyCapture> { [path] = PropertyCapture.Value }));

        try
        {
            var deadline = DateTime.UtcNow + timeout;

            while (DateTime.UtcNow < deadline && !await MainThreadDispatcher.RunAsync(() => request.IsComplete))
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
