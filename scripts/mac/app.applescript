-- The app "FM CoTrainer". app.sh puts the line that sets "repo" on top and compiles it.
-- ASCII only: osacompile may read anything else in the wrong encoding. Texts with umlauts come from app.sh.
property pagePid : ""

on run
	startPage("start")
end run

-- A click on the icon in the Dock while the app is running.
on reopen
	if pageRuns() then
		do shell script "open http://localhost:5128/"
	else
		startPage("page")
	end if
end reopen

on idle
	if pagePid is not "" and not pageRuns() then
		set pagePid to ""
		-- Exits at once if the page already runs in a Terminal window; then all is well.
		try
			do shell script "curl -fs --noproxy '*' -m 5 -o /dev/null http://localhost:5128/"
		on error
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

on startPage(how)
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
