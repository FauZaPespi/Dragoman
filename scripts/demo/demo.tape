Output demo.gif
Set Shell "bash"
Set FontSize 20
Set Width 1200
Set Height 440
Set Padding 28
Set TypingSpeed 30ms
Set Theme { "name": "dragoman", "background": "#0f1a17", "foreground": "#f3ede1", "cursor": "#e8b25c", "selection": "#1f5c4d", "black": "#0f1a17", "red": "#e06c5a", "green": "#5fb39b", "yellow": "#e8b25c", "blue": "#7fb3c9", "magenta": "#c79bd1", "cyan": "#5fb39b", "white": "#f3ede1", "brightBlack": "#6f817b", "brightRed": "#e06c5a", "brightGreen": "#5fb39b", "brightYellow": "#e8b25c", "brightBlue": "#7fb3c9", "brightMagenta": "#c79bd1", "brightCyan": "#5fb39b", "brightWhite": "#ffffff" }
Hide
Type "source env.sh && clear"
Enter
Sleep 500ms
Show
Type "# Translate Markdown. Links and code stay where they were."
Enter
Sleep 400ms
Type `translate '## Bienvenue\n\nLancez `
Type "`make up`"
Type `, puis lisez [la doc](/docs).' fr en`
Sleep 300ms
Enter
Wait+Screen@90s /"\}/
Sleep 2s
Enter
Type "# Moderate comments. Harsh criticism is fine, insults are not."
Enter
Sleep 400ms
Type `moderate "Ton article est nul, j'ai rien appris."`
Enter
Wait+Screen@30s /ok"/
Sleep 1s
Type `moderate "T'es vraiment un sale con."`
Enter
Wait+Screen@30s /insult/
Sleep 3s
