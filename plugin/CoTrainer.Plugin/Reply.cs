// Adapted from MCPFM (MIT, Copyright (c) 2026 Leo Paradowski), see NOTICE.md.
// Copyright (C) 2026 Henning Dillenberger. GNU GPL version 3, see LICENSE.
// Additional permission under GNU GPL version 3 section 7: see LICENSE-EXCEPTION.md.
namespace CoTrainer.Plugin;

internal sealed record Reply(int Status, string Body, string ContentType)
{
    public static Reply Text(int status, string body)
    {
        return new Reply(status, body, "text/plain; charset=utf-8");
    }

    public static Reply Json(string body)
    {
        return new Reply(200, body, "application/json; charset=utf-8");
    }
}
