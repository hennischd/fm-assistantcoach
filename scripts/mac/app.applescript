-- The app "FM CoTrainer". app.sh puts the lines that load AppKit and set "repo" on top and compiles it.
-- ASCII only: osacompile may read anything else in the wrong encoding. Texts with umlauts come from app.sh.
property pagePid : ""
property placeKnown : false -- whether the page has said if it is in a window of its own

on run
	startPage("start")
end run

-- A click on the icon in the Dock while the app is running.
on reopen
	if pageRuns() then
		do shell script (appScript("show"))
	else
		startPage("page")
	end if
end reopen

on idle
	if pagePid is "" then return 3
	if pageRuns() then
		if placeKnown then return 3
		try
			set shownIn to do shell script (appScript("place"))
			-- The window brings its own icon into the Dock, so this one goes.
			if shownIn is "window" then showInDock(false)
			set placeKnown to true
		end try
		return 1
	else
		set pagePid to ""
		-- Exits at once if the page already runs in a Terminal window; then all is well.
		try
			do shell script "curl -fs --noproxy '*' -m 5 -o /dev/null http://localhost:5128/"
		on error
			try
				do shell script (appScript("closed"))
				quit -- the user closed the window
				return 3
			end try
			try
				set message to do shell script (appScript("problem"))
			on error
				set message to "Der Co-Trainer wurde beendet. / Co-Trainer has stopped."
			end try
			complain(message)
			quit
		end try
	end if
	return 3
end idle

on quit
	if pageRuns() then do shell script "kill " & pagePid
	set pagePid to ""
	continue quit
end quit

on showInDock(shown)
	set policy to 1
	if shown then set policy to 0
	current application's NSApplication's sharedApplication()'s setActivationPolicy:policy
end showInDock

on startPage(how)
	set placeKnown to false
	showInDock(true)
	try
		do shell script "test -f " & quoted form of (repo & "/scripts/mac/app.sh")
	on error
		complain("Der Ordner des Co-Trainers fehlt. Ist die Festplatte angeschlossen? Wenn du ihn verschoben hast, doppelklicke dort einmal auf Co-Trainer.command." & return & return & "The Co-Trainer folder is missing. Is the disk connected? If you moved it, double-click Co-Trainer.command there once." & return & return & repo)
		quit
		return
	end try
	set logFile to quoted form of (POSIX path of (path to home folder) & "Library/Logs/FM CoTrainer.log")
	set pagePid to do shell script (appScript(how) & " > " & logFile & " 2>&1 < /dev/null & echo $!")
end startPage

on appScript(action)
	return "/bin/bash " & quoted form of (repo & "/scripts/mac/app.sh") & " " & action
end appScript

on pageRuns()
	if pagePid is "" then return false
	try
		do shell script "kill -0 " & pagePid
		return true
	on error
		return false
	end try
end pageRuns

on complain(message)
	activate
	display dialog message with title "FM CoTrainer" buttons {"OK"} default button 1 with icon caution
end complain
