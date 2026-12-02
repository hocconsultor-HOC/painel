# Painel HC — site só de visualização

Página de entrada com senha. Os dados ficam em `dados/*.bin`, cifrados (AES-256-GCM, com a chave de cada arquivo protegida por RSA-3072 OAEP).
A chave privada está em `chave.json`, cifrada com a senha (PBKDF2-SHA256, 600.000 iterações). Sem a senha, nada é legível.

Este repositório não guarda nenhum dado em texto aberto e nenhuma senha.

## Atualizar (feito pelas tarefas agendadas do painel)

```
python3 ferramentas/site.py dado <id> <arquivo.json>   # um conjunto de dados (ex.: clientes, fundos, com_plano)
python3 ferramentas/site.py docs <marcacoes.json>      # andamento das trocas e marcações do painel
python3 ferramentas/site.py codigo <pasta_do_painel>   # página e scripts do painel
python3 ferramentas/site.py conferir                   # o que está publicado e quando
```

Para cifrar basta a chave pública (`chave_publica.pem`). Depois: `git add -A && git commit && git push`.
