using BepInEx;
using BepInEx.Unity.IL2CPP;

namespace CoTrainer.TestStart;

// For development only. Loads the last save after a start that scripts/mac/teststart.py asked for, through the game's own
// "load last save". On request it quits that game again,
// without saving. It can do nothing else. Without a fresh request, on every normal start, it does nothing.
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
        // Counts once: the next start is a normal one again.
        request.Delete();

        if (age > RequestLifetime)
        {
            Log.LogInfo($"Ignoring a request that is {age.TotalMinutes:0} minutes old.");
            return;
        }

        LastSaveLoader.Report = new Report(Path.Combine(Folder, "report"), Log);
        LastSaveLoader.Report.Say("asked", "The last save will be loaded once the start screen is up.");
        LastSaveLoader.QuitRequest = Path.Combine(Folder, "quit");
        AddComponent<LastSaveLoader>();
    }
}
