using FM.UI;
using Il2CppInterop.Runtime;
using Il2CppInterop.Runtime.Attributes;
using SI.Bindable;
using UnityEngine;
using UnityEngine.UIElements;

namespace CoTrainer.TestStart;

// Waits for the start screen, asks the game to load the last save and confirms the game's question. Afterwards it waits for the
// script's wish to quit: ended by a signal instead, the game crashes while cleaning up.
// Injected into IL2CPP, so it stays public with the IntPtr constructor.
public sealed class LastSaveLoader(IntPtr pointer) : MonoBehaviour(pointer)
{
    private const float LookEvery = 1f;
    // The start screen counts as up once its buttons have stayed the same for this many looks.
    private const int SteadyLooks = 5;
    private const float ScreenTimeout = 240f;
    private const float QuestionTimeout = 20f;

    internal static Report? Report;
    internal static string QuitRequest = "";

    private Step _step = Step.Screen;
    private float _nextLook;
    private float _deadline = -1f;
    private string _lastButtons = "";
    private int _steady;

    private enum Step { Screen, Question, Quit, Done }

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
            Finish("failed", $"Timed out waiting for the {(_step == Step.Screen ? "start screen" : "question")}. Buttons: {Describe(buttons)}");
        }
        else if (_step == Step.Screen)
        {
            WaitForScreen(buttons, now);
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
        handler.ShowConfirmLoadLastSaveDialog();
        _step = Step.Question;
        _deadline = now + QuestionTimeout;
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
        _step = Step.Done;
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
            texts.Clear();
            CollectTexts(part, texts);
        }

        return string.Join(" | ", texts);
    }

    private static void CollectTexts(VisualElement element, List<string> texts)
    {
        if (!element.visible || element.resolvedStyle.display == DisplayStyle.None)
        {
            return;
        }

        if (element.TryCast<TextElement>() is { } label && !string.IsNullOrWhiteSpace(label.text))
        {
            texts.Add(label.text);
        }

        var children = element.hierarchy;

        for (var i = 0; i < children.childCount; i++)
        {
            CollectTexts(children[i], texts);
        }
    }

    private static List<SIButton> VisibleButtons()
    {
        var buttons = new List<SIButton>();

        foreach (var found in Resources.FindObjectsOfTypeAll(Il2CppType.Of<UIDocument>()))
        {
            if (found.TryCast<UIDocument>() is { isActiveAndEnabled: true, rootVisualElement: { } root })
            {
                Collect(root, buttons);
            }
        }

        return buttons;
    }

    private static void Collect(VisualElement element, List<SIButton> buttons)
    {
        if (!element.visible || element.resolvedStyle.display == DisplayStyle.None)
        {
            return;
        }

        if (element.TryCast<SIButton>() is { enabledInHierarchy: true } button)
        {
            buttons.Add(button);
        }

        var children = element.hierarchy;

        for (var i = 0; i < children.childCount; i++)
        {
            Collect(children[i], buttons);
        }
    }

    private static string Describe(List<SIButton> buttons)
    {
        return string.Join(" | ", buttons.Select(button => $"{button.name}: {button.text}"));
    }
}
