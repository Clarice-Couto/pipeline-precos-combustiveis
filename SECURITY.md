# Segurança

Este projeto não guarda senha, token nem chave de API. Ele só lê dados públicos da ANP.

## O que foi feito para manter o projeto seguro

- **Download restrito**: o robô só baixa arquivos de `https://www.gov.br`, recusa HTTP sem criptografia, recusa redirecionamento para outro domínio e para arquivos acima de 80 MB.
- **Conteúdo conferido**: antes de usar um arquivo, o pipeline confere se o cabeçalho é mesmo de um CSV da ANP. O CSV é lido como texto, nada nele é executado.
- **Permissões mínimas no GitHub Actions**: os workflows têm só leitura por padrão. Só a etapa que salva os resultados pode escrever, e apenas neste repositório.
- **Dependências com versão fixa**, checadas a cada push com `pip-audit` (vulnerabilidades conhecidas) e atualizadas pelo Dependabot.
- **Análise de código** com as regras de segurança do `ruff` (Bandit).
- **Painel sem servidor**: o site é estático, sem banco de dados nem formulário. Os cabeçalhos HTTP (`vercel.json`) bloqueiam scripts de terceiros (CSP), uso em iframe e acesso a câmera, microfone e localização. O JavaScript nunca insere dados como HTML.
- **Dados pessoais**: a base da ANP traz CNPJ e endereço de postos, que são dados públicos de empresas. O painel só publica médias por estado e cidade.

## Encontrou um problema?

Abra uma issue sem detalhes sensíveis ou use "Report a vulnerability" na aba Security do repositório.
