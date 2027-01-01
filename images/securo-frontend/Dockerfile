FROM ghcr.io/securo-finance/securo-frontend:0.27.0@sha256:6c57c7fd672d82d4a3c4a7555e308e7b2cceb4223b13807991d8eb4867000cdf
# O upstream já roda como nginx (101:101) na porta 8080. A instrução repete o USER para gerar
# manifesto próprio: sem instrução nenhuma o Copacetic recusa a imagem ("exactly one source").
USER 101:101
