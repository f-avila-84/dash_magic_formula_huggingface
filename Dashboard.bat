@echo off
echo Iniciando o Dashboard Dash via Anaconda...
echo Esta janela deve permanecer aberta enquanto o Dashboard estiver em uso no navegador.
echo Por favor, NAO FECHE esta janela manualmente.
echo.

REM Navega para o diretorio onde este arquivo .bat esta (e onde app.py deve estar)
cd /d "%~dp0"

REM Chama o script de ativacao do Anaconda.
REM MUITO IMPORTANTE: Substitua o caminho abaixo pelo caminho que voce encontrou no Passo 1 da sua configuracao do Anaconda.
REM Exemplo: call "C:\Users\SeuUsuario\anaconda3\condabin\activate.bat"
call "C:\Users\Felipe\anaconda3\condabin\activate.bat"

REM Ativa o ambiente 'base' do Anaconda.
REM Se o Dash foi instalado em um ambiente Conda diferente de 'base', mude 'base' para o nome do seu ambiente.
call conda activate base

REM Agora, executa o aplicativo Dash
python app.py

REM Adiciona PAUSE para que a janela nao feche automaticamente ao final
echo.
echo O Dashboard Dash foi encerrado ou encontrou um erro.
echo Pressione qualquer tecla para fechar esta janela...
pause