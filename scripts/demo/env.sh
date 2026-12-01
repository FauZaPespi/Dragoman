export PS1='\[\e[38;2;95;179;155m\]$ \[\e[0m\]'
translate() { curl -s "localhost:$P/v1/translate" -H "Authorization: Bearer $T" \
  -d "{\"text\": \"$1\", \"source\": \"$2\", \"target\": \"$3\"}"; echo; }
moderate() { curl -s "localhost:$P/v1/moderate" -H "Authorization: Bearer $T" -d "{\"text\": \"$1\"}"; echo; }
