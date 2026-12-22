// Copyright (C) 2026 Henning Dillenberger. GNU GPL version 3, see LICENSE.
// Additional permission under GNU GPL version 3 section 7: see LICENSE-EXCEPTION.md.
using BepInEx;
using BepInEx.Unity.IL2CPP;
using CoTrainer.Plugin.Data;

namespace CoTrainer.Plugin;

// Entry point: BepInEx loads this into Football Manager 27, on macOS and Windows alike. It only answers questions
// about the loaded career on localhost. Nothing here changes the game or its files.
[BepInPlugin(Id, Name, Version)]
public sealed class Plugin : BasePlugin
{
    public const string Id = "fm.cotrainer.bridge";
    public const string Name = "FM CoTrainer Bridge";
    public const string Version = "0.1.0";

    private BridgeServer? _server;

    public override void Load()
    {
        var port = Config.Bind("Bridge", "Port", BridgeServer.DefaultPort, "Localhost port the CoTrainer server talks to the game on.").Value;

        var allowUnchecked = Config.Bind("Bridge", "AllowUncheckedReads", false,
            "For development on a copy of a save only: also answer reads that may change the game's state.").Value;

        AddComponent<MainThreadDispatcher>();

        _server = new BridgeServer(port, allowUnchecked ? null : CheckedReads.Load(), Log);
        _server.Start();
    }

    public override bool Unload()
    {
        _server?.Dispose();
        return true;
    }
}
