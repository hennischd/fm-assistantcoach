using System.Collections.Specialized;
using System.IO;
using System.Net;
using System.Text;
using BepInEx.Logging;
using CoTrainer.Plugin.Data;
using CoTrainer.Plugin.Inspection;
using CoTrainer.Plugin.Writes;

namespace CoTrainer.Plugin;

// The bridge's HTTP side, localhost only. It reads, except for one thing: setting the filter of the game's player search. The query language of /get follows MCPFM's, so its
// findings about the game's property paths carry over.
internal sealed class BridgeServer(int port, CheckedReads? checkedReads, ManualLogSource log) : IDisposable
{
    public const int DefaultPort = 5127;
    private const string OwnHeader = "X-CoTrainer";

    private const string Help =
        "FM CoTrainer bridge. Endpoints: /status, /squad?props=, /get?root=Human&props=A,B.C with optional "
        + "base=, list=, itemAs=, index=, skip=, take=, each=Name:from:to, ctx=Name:value, ref=Name:path, refList=Name:path, "
        + "contexts=true, debug=true, timeoutMs=; /catalog?set=property|reference|context&filter=, "
        + "/schema?type=person|team|club|...&filter=, /enums?types=, /names?ids=. Only reads on the checked list are answered. "
        + "POST with the header X-CoTrainer: true: /player-search?position=<bit>&known=true, /player-search/restore.";

    // Data requests wait a few frames per step for the game to answer.
    private static readonly TimeSpan RequestTimeout = TimeSpan.FromSeconds(75);
    private static readonly TimeSpan DefaultAnswerTimeout = TimeSpan.FromSeconds(3);
    private static readonly TimeSpan MaxAnswerTimeout = TimeSpan.FromSeconds(30);
    private static readonly TimeSpan AcceptRetryDelay = TimeSpan.FromMilliseconds(200);

    private readonly HttpListener _listener = new();

    public void Start()
    {
        _listener.Prefixes.Add($"http://localhost:{port}/");
        _listener.Start();
        _ = Task.Run(AcceptLoopAsync);
        log.LogInfo($"Listening on http://localhost:{port}/");
    }

    public void Dispose()
    {
        _listener.Close();
    }

    private async Task AcceptLoopAsync()
    {
        while (_listener.IsListening)
        {
            try
            {
                var context = await _listener.GetContextAsync();
                _ = HandleAsync(context);
            }
            catch (Exception) when (!_listener.IsListening)
            {
                return;
            }
            catch (Exception exception)
            {
                // One bad connection mustn't stop the bridge.
                log.LogWarning($"Accepting a request failed: {exception.Message}");
                await Task.Delay(AcceptRetryDelay);
            }
        }
    }

    private async Task HandleAsync(HttpListenerContext context)
    {
        var reply = await AnswerAsync(context.Request);

        try
        {
            var bytes = Encoding.UTF8.GetBytes(reply.Body);
            context.Response.StatusCode = reply.Status;
            context.Response.ContentType = reply.ContentType;
            context.Response.ContentLength64 = bytes.Length;
            await context.Response.OutputStream.WriteAsync(bytes);
            context.Response.Close();
        }
        catch (Exception exception) when (exception is HttpListenerException or IOException or ObjectDisposedException or InvalidOperationException)
        {
            // The client left before the answer.
            log.LogDebug($"A client left before its answer: {exception.Message}");
        }
    }

    private async Task<Reply> AnswerAsync(HttpListenerRequest request)
    {
        using var expiry = new CancellationTokenSource();

        try
        {
            var path = request.Url!.AbsolutePath;
            var searches = path.StartsWith("/player-search", StringComparison.Ordinal);

            // A web page open in the browser can't send this header to localhost, so it can't set the search either.
            if (searches ? request.HttpMethod != "POST" || request.Headers[OwnHeader] != "true" : request.HttpMethod != "GET")
            {
                return Reply.Text(405, $"Use GET to read. Only the player search takes POST, with the header {OwnHeader}: true.");
            }

            if (Route(path, request.QueryString) is not { } route)
            {
                return Reply.Text(404, Help);
            }

            // Work this request queues for the main thread is dropped once it has expired.
            MainThreadDispatcher.RequestExpiry.Value = expiry.Token;
            var work = route();

            if (await Task.WhenAny(work, Task.Delay(RequestTimeout)) == work)
            {
                return Reply.Json(await work);
            }

            expiry.Cancel();
            return Reply.Text(504, "The game didn't answer in time (is it busy processing?).");
        }
        catch (ArgumentException exception)
        {
            return Reply.Text(400, exception.Message);
        }
        catch (InvalidOperationException exception)
        {
            // Mostly "no career loaded yet" or a record without a value.
            return Reply.Text(409, exception.Message);
        }
        catch (Exception exception)
        {
            log.LogError(exception);
            return Reply.Text(500, exception.Message);
        }
    }

    private Func<Task<string>>? Route(string path, NameValueCollection query) => path switch
    {
        "/status" => OnMainThread(() => Json.Serialize(GameStatus.Describe())),
        "/squad" => () => DataQueries.RunAsync(Checked(SquadQuery(query)), AnswerTimeout(query), query["debug"] == "true"),
        "/get" => () => DataQueries.RunAsync(Checked(GetQuery(query)), AnswerTimeout(query), query["debug"] == "true"),
        "/player-search" => () => PlayerSearch.SearchAsync(
            (uint)(OptionalInt(query["position"]) ?? 0), query["known"] == "true", AnswerTimeout(query)),
        "/player-search/restore" => () => PlayerSearch.RestoreAsync(AnswerTimeout(query)),
        "/catalog" => OnMainThread(() => Json.Serialize(IdentifierCatalog.Describe(query["set"], query["filter"]))),
        "/schema" => OnMainThread(() => PropertySchema.Describe(query["type"] ?? "person", query["filter"])),
        "/enums" => OnMainThread(() => Json.Serialize(EnumCatalog.Describe(query["types"]))),
        "/names" => OnMainThread(() => Json.Serialize(IdentifierCatalog.NamesOf(query["ids"]))),
        _ => null
    };

    private static Func<Task<string>> OnMainThread(Func<string> work)
    {
        return () => MainThreadDispatcher.RunAsync(work);
    }

    private DataQuery Checked(DataQuery query)
    {
        checkedReads?.Require(query);
        return query;
    }

    private static DataQuery GetQuery(NameValueCollection query)
    {
        return new DataQuery(
            Root: NullIfEmpty(query["root"]) ?? DataQueries.HumanRoot,
            Paths: Properties(query, []),
            BasePath: NullIfEmpty(query["base"]),
            ListPath: NullIfEmpty(query["list"]),
            ItemAs: NullIfEmpty(query["itemAs"]),
            Index: OptionalInt(query["index"]),
            Each: NullIfEmpty(query["each"]) is { } each ? ContextRange.Parse(each) : null,
            Contexts: (query.GetValues("ctx") ?? []).Select(ContextLiteral.Parse).ToList(),
            ContextPaths: ContextPaths(query),
            WithHumanAndTeam: query["contexts"] == "true",
            Skip: OptionalInt(query["skip"]),
            Take: OptionalInt(query["take"]));
    }

    // The first team's players, one row each, seen through the manager's eyes (the game masks what they don't know).
    private static DataQuery SquadQuery(NameValueCollection query)
    {
        return new DataQuery(
            Root: DataQueries.HumanRoot,
            Paths: Properties(query, DataQueries.DefaultPlayerProperties),
            ListPath: DataQueries.SquadPath,
            WithHumanAndTeam: true);
    }

    private static List<ContextPath> ContextPaths(NameValueCollection query)
    {
        return (query.GetValues("ref") ?? [])
            .Select(ContextPath.Parse)
            .Concat((query.GetValues("refList") ?? []).Select(ContextPath.ParseList))
            .ToList();
    }

    private static IReadOnlyList<string> Properties(NameValueCollection query, IReadOnlyList<string> fallback)
    {
        var requested = (query["props"] ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        return requested.Length > 0 ? requested : fallback;
    }

    private static TimeSpan AnswerTimeout(NameValueCollection query)
    {
        var milliseconds = OptionalInt(query["timeoutMs"]) ?? (int)DefaultAnswerTimeout.TotalMilliseconds;
        return TimeSpan.FromMilliseconds(Math.Clamp(milliseconds, 100, (int)MaxAnswerTimeout.TotalMilliseconds));
    }

    private static int? OptionalInt(string? value)
    {
        return NullIfEmpty(value) is { } text
            ? int.TryParse(text, out var parsed) ? parsed : throw new ArgumentException($"Expected a whole number, got '{text}'.")
            : null;
    }

    private static string? NullIfEmpty(string? value)
    {
        return string.IsNullOrWhiteSpace(value) ? null : value;
    }
}
