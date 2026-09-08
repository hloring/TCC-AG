package br.cefetmg.tupc;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;

/**
 * Algoritmo genetico para o UCTP no formato ITC 2019.
 *
 * <p>Escolhas de projeto e sua fundamentacao:
 *
 * <ul>
 *   <li><b>Modelo geracional com elitismo.</b> O esquema geracional e o AG canonico de
 *       HOLLAND (1975) e GOLDBERG (1989); a retencao dos {@code nElite} melhores individuos e o
 *       elitismo de DE JONG (1975), que torna monotonica a sequencia do melhor individuo e e
 *       condicao suficiente usual para convergencia ao otimo global em tempo infinito
 *       (RUDOLPH, 1994).
 *   <li><b>Selecao por torneio (k = 3).</b> Independe da escala do valor de aptidao —
 *       propriedade necessaria aqui, pois o termo {@code M * H(x)} produz magnitudes muito
 *       diferentes entre individuos viaveis e inviaveis, o que degradaria a selecao
 *       proporcional. Analise comparativa em GOLDBERG e DEB (1991).
 *   <li><b>Cruzamento uniforme.</b> Cada gene e herdado de um dos pais com probabilidade 1/2
 *       (SYSWERDA, 1989). Preferivel ao cruzamento de um ou dois pontos porque a codificacao nao
 *       tem estrutura de vizinhanca posicional: genes adjacentes no vetor nao sao aulas
 *       relacionadas, logo blocos contiguos nao constituem <i>building blocks</i> significativos.
 *   <li><b>Mutacao por reamostragem no dominio.</b> O alelo e sorteado uniformemente em D_i,
 *       preservando por construcao a viabilidade unaria. Taxa por gene de 1/n, valor padrao
 *       recomendado para codificacoes de comprimento n (MUHLENBEIN, 1992; BACK, 1993).
 * </ul>
 */
public final class AlgoritmoGenetico {

  /** Parametros do AG. */
  public static final class Config {
    public int tamanhoPopulacao = 100;
    public int geracoes = 300;
    public double probCruzamento = 0.9;
    public double probMutacao = 0.2; // probabilidade de aplicar mutacao ao individuo
    public Double probGene = null; // probabilidade por gene; null => 1/n
    public int torneio = 3;
    public int nElite = 2;
    public long semente = 42L;
  }

  /** Registro de uma geracao, para a curva de convergencia. */
  public record Registro(int geracao, double melhor, double media, double pior) {}

  private final Avaliador av;
  private final Config cfg;
  private final int[] tam;
  private final int n;
  private final Random rng;
  private final List<Registro> historico = new ArrayList<>();

  public AlgoritmoGenetico(Avaliador av, Config cfg) {
    this.av = av;
    this.cfg = cfg;
    this.n = av.dominios.size();
    this.tam = new int[n];
    for (int i = 0; i < n; i++) {
      tam[i] = av.dominios.get(i).size();
    }
    this.rng = new Random(cfg.semente);
  }

  public List<Registro> historico() {
    return historico;
  }

  private int[] gerarIndividuo() {
    int[] x = new int[n];
    for (int i = 0; i < n; i++) {
      x[i] = rng.nextInt(tam[i]);
    }
    return x;
  }

  /** Reamostragem uniforme no dominio de cada gene selecionado, garantindo mudanca efetiva. */
  private void mutar(int[] x) {
    double p = cfg.probGene != null ? cfg.probGene : 1.0 / n;
    for (int i = 0; i < n; i++) {
      if (tam[i] > 1 && rng.nextDouble() < p) {
        int novo = rng.nextInt(tam[i] - 1);
        x[i] = novo < x[i] ? novo : novo + 1;
      }
    }
  }

  /** Cruzamento uniforme (SYSWERDA, 1989). */
  private void cruzar(int[] a, int[] b) {
    for (int i = 0; i < n; i++) {
      if (rng.nextBoolean()) {
        int t = a[i];
        a[i] = b[i];
        b[i] = t;
      }
    }
  }

  /** Selecao por torneio de tamanho k (GOLDBERG; DEB, 1991). */
  private int torneio(double[] fit) {
    int melhor = rng.nextInt(fit.length);
    for (int i = 1; i < cfg.torneio; i++) {
      int c = rng.nextInt(fit.length);
      if (fit[c] < fit[melhor]) {
        melhor = c;
      }
    }
    return melhor;
  }

  /** Executa o AG e devolve o melhor individuo encontrado. */
  public int[] executar(boolean verboso) {
    int pop = cfg.tamanhoPopulacao;
    int[][] p = new int[pop][];
    double[] f = new double[pop];
    for (int i = 0; i < pop; i++) {
      p[i] = gerarIndividuo();
      f[i] = av.avaliar(p[i]);
    }

    int iMelhor = argmin(f);
    int[] melhor = p[iMelhor].clone();
    double fMelhor = f[iMelhor];

    for (int g = 1; g <= cfg.geracoes; g++) {
      Integer[] ordem = new Integer[pop];
      for (int i = 0; i < pop; i++) {
        ordem[i] = i;
      }
      final double[] ff = f;
      java.util.Arrays.sort(ordem, Comparator.comparingDouble(i -> ff[i]));

      int[][] nova = new int[pop][];
      double[] fNova = new double[pop];
      for (int e = 0; e < cfg.nElite; e++) {
        nova[e] = p[ordem[e]].clone();
        fNova[e] = f[ordem[e]];
      }

      for (int i = cfg.nElite; i < pop; i++) {
        nova[i] = p[torneio(f)].clone();
        fNova[i] = Double.NaN;
      }
      for (int i = cfg.nElite + 1; i < pop; i += 2) {
        if (rng.nextDouble() < cfg.probCruzamento) {
          cruzar(nova[i - 1], nova[i]);
          fNova[i - 1] = Double.NaN;
          fNova[i] = Double.NaN;
        }
      }
      for (int i = cfg.nElite; i < pop; i++) {
        if (rng.nextDouble() < cfg.probMutacao) {
          mutar(nova[i]);
          fNova[i] = Double.NaN;
        }
      }
      for (int i = 0; i < pop; i++) {
        if (Double.isNaN(fNova[i])) {
          fNova[i] = av.avaliar(nova[i]);
        }
      }

      p = nova;
      f = fNova;

      int im = argmin(f);
      if (f[im] < fMelhor) {
        fMelhor = f[im];
        melhor = p[im].clone();
      }

      double soma = 0;
      double pior = Double.NEGATIVE_INFINITY;
      for (double v : f) {
        soma += v;
        pior = Math.max(pior, v);
      }
      historico.add(new Registro(g, f[im], soma / pop, pior));
      if (verboso && (g % 25 == 0 || g == 1)) {
        System.out.printf(
            "g%4d F*=%.1f Fm=%.1f | %s%n", g, f[im], soma / pop, av.custo(melhor));
      }
    }
    return melhor;
  }

  private static int argmin(double[] v) {
    int k = 0;
    for (int i = 1; i < v.length; i++) {
      if (v[i] < v[k]) {
        k = i;
      }
    }
    return k;
  }
}
