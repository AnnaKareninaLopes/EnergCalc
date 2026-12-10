# EnergCalc

Ferramenta *web* para calcular a **demanda contratada ótima** de unidades consumidoras do
**Grupo A** (alta tensão), na modalidade tarifária **Verde**, a partir das faturas de energia.

Desenvolvida como Trabalho de Conclusão de Curso em Ciência da Computação no
Instituto Federal de Minas Gerais – *Campus* Formiga.

## O que a ferramenta faz

- Lê as faturas em PDF da Cemig e extrai demanda medida, tarifas e impostos
  (as faturas também podem ser cadastradas manualmente).
- Organiza os dados por empresa e por instalação (unidade consumidora).
- Calcula a demanda contratada de menor custo com um modelo de Programação Linear
  Inteira Mista (PLIM), resolvido pelo *solver* CBC.
- Mostra o resultado com a economia estimada, gráficos mensais e um simulador para
  comparar outros valores de demanda contratada.

## Tecnologias

| Parte | Tecnologia |
|---|---|
| Linguagem | Python 3.14 |
| Aplicação *web* | Django 6.0 |
| Otimização | PuLP 3.3 + CBC |
| Leitura dos PDFs | pdfplumber |
| Banco de dados | PostgreSQL 18 |
| Interface | Bootstrap 5, Chart.js |
| Implantação | Docker (Django + Gunicorn, PostgreSQL e nginx) |

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `accounts/` | cadastro, *login* e recuperação de senha |
| `companies/` | empresas e instalações |
| `energy/` | faturas: envio, leitura dos PDFs (`service/pdf_extraction.py`) e conferência |
| `analysis/` | cálculo da demanda contratada (`services/optimization.py`) e resultados |
| `core/` | páginas gerais e funções compartilhadas |
| `nginx/` | configuração do servidor nginx |

## Como executar (Docker)

Pré-requisito: [Docker](https://www.docker.com/) instalado.

1. Copie o modelo de configuração:

   ```
   copy .env.docker.example .env.docker        (Windows)
   cp .env.docker.example .env.docker          (Linux/macOS)
   ```

2. Abra o `.env.docker` e troque os valores `COLE_AQUI_...`, seguindo as instruções
   do próprio arquivo (chave secreta e senha do banco; o e-mail é opcional).

3. Suba os contêineres:

   ```
   docker compose up --build
   ```

4. Acesse <http://localhost:8080> e crie uma conta.
   Para criar um administrador:

   ```
   docker compose exec web python manage.py createsuperuser
   ```

## Testes

Com os contêineres em execução:

```
docker compose exec web python manage.py test
```

## Dados

Nenhuma fatura acompanha este repositório. As faturas utilizadas no trabalho pertencem
às instituições participantes e não são públicas. Os PDFs enviados à ferramenta ficam
armazenados apenas no servidor e só podem ser acessados pelo usuário que os enviou.
