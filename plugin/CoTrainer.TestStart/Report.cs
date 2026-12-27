using BepInEx.Logging;

namespace CoTrainer.TestStart;

// What happened, one line each: a word for the script, a tab, a text for people.
internal sealed class Report(string path, ManualLogSource log)
{
    public void Say(string state, string detail)
    {
        log.LogInfo($"{state}: {detail}");
        File.AppendAllText(path, $"{state}\t{detail.ReplaceLineEndings(" ")}\n");
    }
}
