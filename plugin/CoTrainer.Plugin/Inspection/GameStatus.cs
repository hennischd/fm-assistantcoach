// Copyright (C) 2026 Henning Dillenberger. GNU GPL version 3, see LICENSE.
// Additional permission under GNU GPL version 3 section 7: see LICENSE-EXCEPTION.md.
using UnityEngine;

namespace CoTrainer.Plugin.Inspection;

// Which game the bridge runs in. Whether a career is loaded is a data question, which the server asks through /get.
// Main thread only.
internal static class GameStatus
{
    public static Dictionary<string, object?> Describe()
    {
        return new Dictionary<string, object?>
        {
            ["bridge"] = Plugin.Version,
            ["product"] = Application.productName,
            ["gameVersion"] = Application.version,
            ["unity"] = Application.unityVersion,
            ["platform"] = Application.platform.ToString()
        };
    }
}
