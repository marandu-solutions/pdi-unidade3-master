PROJETO DE PROCESSAMENTO DIGITAL DE IMAGENS

O relatório corrigido está em:
Relatorio_Corrigido_Processamento_Imagens.docx

ESTRUTURA
- dataset/originais: imagens originais utilizadas no projeto.
- dataset/referencias: máscaras de referência disponíveis.
- mascaras: máscaras geradas automaticamente.
- resultados: arquivos CSV e embeddings gerados pelos experimentos.
- *.py: scripts de segmentação, extração de características, comparação e avaliação.

ORDEM SUGERIDA DE EXECUÇÃO (na pasta do projeto)
1. Instalar as dependências: pip install -r requirements.txt
2. python segmentacao.py
3. python caracteristicas.py
4. python extrator_dinov2.py (baixa/carrega o modelo DINOv2; requer internet na primeira execução)
5. python experimentos_intensidade.py
6. python comparar_tradicional_dinov2.py
7. python avaliar_segmentacao.py
8. Gerar gráficos com graficos.py e graficos_intensidades.py, se desejado.

OBSERVAÇÕES IMPORTANTES
- O relatório analisa os resultados CSV que já estavam no projeto.
- A avaliação de segmentação disponível cobre cinco máscaras de referência; não deve ser apresentada como validação de todas as 160 imagens.
- O experimento de intensidades disponível contém 20 imagens e 700 comparações.
- A comparação geral disponível contém 160 imagens e 1.280 comparações.
- O DINOv2 atual extrai o vetor da imagem completa; a máscara não é aplicada ao vetor profundo.
- Não inclua a pasta .venv ao enviar o projeto. Recrie o ambiente com as dependências abaixo.
