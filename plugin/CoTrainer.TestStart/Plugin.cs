using BepInEx;
using BepInEx.Unity.IL2CPP;

namespace CoTrainer.TestStart;

// For development only. Loads a save after a start that scripts/mac/teststart.py asked for, through the game's own screens.
// On request it quits that game again, without saving. It can do nothing else. Without a fresh request, on every normal start, it does nothing.
[BepInPlugin("fm.cotrainer.teststart", "FM CoTrainer Test Start", "1.0.0")]
public sealed class Plugin : BasePlugin
{
    // Older requests belong to a start that never came.
    private static readonly TimeSpan RequestLifetime = TimeSpan.FromMinutes(5);

    private static readonly string Folder =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".fm-cotrainer", "teststart");

    public override void Load()
    {
        var request = new FileInfo(Path.Combine(Folder, "request"));

        if (!request.Exists)
        {
            return;
        }

        var age = DateTime.UtcNow - request.LastWriteTimeUtc;
        SaveLoader.Save = File.ReadAllText(request.FullName).Trim();
        // Counts once: the next start is a normal one again.
        request.Delete();

        if (age > RequestLifetime)
        {
            Log.LogInfo($"Ignoring a request that is {age.TotalMinutes:0} minutes old.");
            return;
        }

        SaveLoader.Report = new Report(Path.Combine(Folder, "report"), Log);
        SaveLoader.Report.Say("asked", $"Once the start screen is up, this gets loaded: {(SaveLoader.Save.Length > 0 ? SaveLoader.Save : "the last save")}");
        SaveLoader.QuitRequest = Path.Combine(Folder, "quit");
        AddComponent<SaveLoader>();
    }
}
