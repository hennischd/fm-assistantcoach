using FM.UI;
using Il2CppInterop.Runtime;
using Il2CppInterop.Runtime.Attributes;
using SI.Bindable;
using SI.UI;
using UnityEngine;
using UnityEngine.UIElements;

namespace CoTrainer.TestStart;

// Waits for the start screen and has the game load a save: the last one through the game's own question, any other one through
// its load screen. Afterwards it waits for the script's wish to quit: ended by a signal instead, the game crashes while
// cleaning up.
// Injected into IL2CPP, so it stays public with the IntPtr constructor.
public sealed class SaveLoader(IntPtr pointer) : MonoBehaviour(pointer)
{
    private const float LookEvery = 1f;
    // The start screen counts as up once its buttons have stayed the same for this many looks.
    private const int SteadyLooks = 5;
    // How long the load screen may take to show the row that was selected.
    private const int PatientLooks = 15;
    private const float ScreenTimeout = 240f;
    private const float QuestionTimeout = 20f;
    private const float LoadScreenTimeout = 180f;
    // On top of that for each save in the list.
    private const float SecondsPerRow = 3f;

    private const string LoadTile = "MainMenuLoadGame";
    private const string LoadScreen = "LoadGameBrowserFullscreen";
    private const string LoadScreenButtons = "LoadGameBottomBar";

    internal static Report? Report;
    internal static string QuitRequest = "";
    // Empty for the one the game calls the last.
    internal static string Save = "";

    private Step _step = Step.Screen;
    private float _nextLook;
    private float _deadline = -1f;
    private string _lastButtons = "";
    private int _steady;
    private int _row = -1;
    private int _looksAtRow;

    private enum Step { Screen, Question, LoadScreen, Quit, Done }

    public void Update()
    {
        var now = Time.realtimeSinceStartup;

        if (_step == Step.Done || now < _nextLook)
        {
            return;
        }

        _nextLook = now + LookEvery;

        if (_deadline < 0)
        {
            _deadline = now + ScreenTimeout;
        }

        try
        {
            Look(now);
        }
        catch (Exception exception)
        {
            Finish("failed", exception.ToString());
        }
    }

    private void Look(float now)
    {
        var buttons = _step == Step.Quit ? [] : VisibleButtons();

        if (_step == Step.Quit)
        {
            QuitIfAsked();
        }
        else if (now > _deadline)
        {
            // The buttons tell what the screen showed instead.
            Finish("failed", $"Timed out at the step {_step}{(Save.Length > 0 ? $", looking for {Save}" : "")}. Buttons: {Describe(buttons)}");
        }
        else if (_step == Step.Screen)
        {
            WaitForScreen(buttons, now);
        }
        else if (_step == Step.LoadScreen)
        {
            FindSave(buttons);
        }
        else if (QuestionButton(buttons) is { } confirm)
        {
            // The question names the save.
            Report!.Say("confirming", TextAround(confirm));
            confirm.SimulateButtonClick(true);
            Report.Say("loading", "The game is loading its last save.");
            _step = Step.Quit;
        }
    }

    [HideFromIl2Cpp]
    private void WaitForScreen(List<SIButton> buttons, float now)
    {
        var described = Describe(buttons);
        _steady = buttons.Count > 0 && described == _lastButtons ? _steady + 1 : 0;
        _lastButtons = described;

        if (_steady < SteadyLooks || Handler() is not { } handler)
        {
            return;
        }

        // A question of the game's own, such as after a crash, is for the user: nothing gets pressed that wasn't asked for.
        if (QuestionButton(buttons) is not null)
        {
            Finish("failed", $"The game is already asking something. Buttons: {described}");
            return;
        }

        Report!.Say("screen", described);

        if (Save.Length == 0)
        {
            handler.ShowConfirmLoadLastSaveDialog();
            _step = Step.Question;
            _deadline = now + QuestionTimeout;
        }
        else if (buttons.FindAll(button => IsInside(button, LoadTile)) is [var tile])
        {
            tile.SimulateButtonClick(true);
            _step = Step.LoadScreen;
            _deadline = now + LoadScreenTimeout;
        }
        else
        {
            Finish("failed", "The start screen has no way to the load screen.");
        }
    }

    // Selects one row of the load screen after the other until the wanted save is in the selected row and the screen also shows it
    // as the selected one. Only then the load button gets pressed, never the one for deleting beside it.
    [HideFromIl2Cpp]
    private void FindSave(List<SIButton> buttons)
    {
        if (VisibleElements().Find(element => element.name == LoadScreen) is not { } screen)
        {
            return;
        }

        var elements = new List<VisualElement>();
        Collect(screen, elements);
        var table = elements.Select(element => element.TryCast<StreamedTable>()).FirstOrDefault(found => found is not null);
        var list = elements.Select(element => element.TryCast<VirtualisedList>())
            .FirstOrDefault(found => found is not null && table is not null && IsInside(found, table.name));

        if (table is null || list is null || table.ListItemCount == 0)
        {
            return;
        }

        _looksAtRow++;
        var names = elements.FindAll(element => element.TryCast<TextElement>()?.text == Save);
        // The screen follows the selection with a delay and may still show an earlier row, so the row itself has to match too.
        // FindIndex adds what the list has scrolled, which the position already contains. (GetVisibleItem crashed the game.)
        var scrolled = new Vector2(0, list.ScrollOffset);
        var inRow = names.Exists(name => IsInside(name, table.name) && list.worldBound.Contains(name.worldBound.center)
            && list.FindIndex(list, list.WorldToLocal(name.worldBound.center) - scrolled) == _row);
        var shown = inRow && names.Exists(name => !IsInside(name, table.name));

        if (_row >= 0 && (inRow && !shown ? _looksAtRow < PatientLooks : !inRow && _looksAtRow < 2))
        {
            return;
        }

        if (!shown)
        {
            if (_row < 0)
            {
                _deadline = Time.realtimeSinceStartup + LoadScreenTimeout + table.ListItemCount * SecondsPerRow;
            }

            _row = (_row + 1) % table.ListItemCount;
            _looksAtRow = 0;
            list.ScrollTo(_row);
            list.SetSelection(_row);
            return;
        }

        var load = buttons.FindAll(button => IsInside(button, LoadScreenButtons) && button.name.StartsWith("button-primary"));

        if (load.Count != 1)
        {
            Finish("failed", $"The load screen has {load.Count} load buttons. Buttons: {Describe(buttons)}");
            return;
        }

        Report!.Say("selected", $"{Save} in row {_row + 1} of {table.ListItemCount}");
        load[0].SimulateButtonClick(true);
        Report.Say("loading", "The game is loading the selected save.");
        _step = Step.Quit;
    }

    // The game's own way to quit without asking or saving.
    private void QuitIfAsked()
    {
        if (!File.Exists(QuitRequest))
        {
            return;
        }

        File.Delete(QuitRequest);
        Finish("quitting", "The game quits without saving.");
        GlobalGameModule.ForceQuitGame(0);
    }

    private void Finish(string state, string detail)
    {
        // After a failure the script can still ask to quit.
        _step = state == "failed" ? Step.Quit : Step.Done;
        Report!.Say(state, detail);
    }

    private static LoadGameHandlerModule? Handler()
    {
        var found = Resources.FindObjectsOfTypeAll(Il2CppType.Of<LoadGameHandlerModule>());
        return found.Length > 0 ? found[0].TryCast<LoadGameHandlerModule>() : null;
    }

    private static SIButton? QuestionButton(List<SIButton> buttons)
    {
        return buttons.Find(button => button.name == FMDialogHandler.PrimaryButton);
    }

    // The texts of the smallest part of the screen that holds the button and more than buttons say: the question itself.
    private static string TextAround(SIButton button)
    {
        var texts = new List<string>();

        for (var part = button.hierarchy.parent; part is not null && texts.Sum(text => text.Length) < 60; part = part.hierarchy.parent)
        {
            var elements = new List<VisualElement>();
            Collect(part, elements);
            texts = elements.Select(element => element.TryCast<TextElement>()?.text).OfType<string>()
                .Where(text => !string.IsNullOrWhiteSpace(text)).ToList();
        }

        return string.Join(" | ", texts);
    }

    private static bool IsInside(VisualElement element, string name)
    {
        for (var part = element; part is not null; part = part.hierarchy.parent)
        {
            if (part.name == name)
            {
                return true;
            }
        }

        return false;
    }

    private static List<SIButton> VisibleButtons()
    {
        return VisibleElements().Select(element => element.TryCast<SIButton>()).OfType<SIButton>()
            .Where(button => button.enabledInHierarchy).ToList();
    }

    private static List<VisualElement> VisibleElements()
    {
        var elements = new List<VisualElement>();

        foreach (var found in Resources.FindObjectsOfTypeAll(Il2CppType.Of<UIDocument>()))
        {
            if (found.TryCast<UIDocument>() is { isActiveAndEnabled: true, rootVisualElement: { } root })
            {
                Collect(root, elements);
            }
        }

        return elements;
    }

    private static void Collect(VisualElement element, List<VisualElement> elements)
    {
        if (!element.visible || element.resolvedStyle.display == DisplayStyle.None)
        {
            return;
        }

        elements.Add(element);
        var children = element.hierarchy;

        for (var i = 0; i < children.childCount; i++)
        {
            Collect(children[i], elements);
        }
    }

    private static string Describe(List<SIButton> buttons)
    {
        return string.Join(" | ", buttons.Select(button => $"{button.name}: {button.text}"));
    }
}
