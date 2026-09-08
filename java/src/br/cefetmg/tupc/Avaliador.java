package br.cefetmg.tupc;

import br.cefetmg.tupc.Modelo.Alelo;
import br.cefetmg.tupc.Modelo.Restricao;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Funcao objetivo do AG.
 *
 * <p>Seja x = (g_1, ..., g_n) um individuo e A(x) a atribuicao decodificada. O problema e de
 * <b>minimizacao</b>:
 *
 * <pre>
 *   F(x) = W_o * Ocio(x)  +  M * H(x)  +  S(x)
 *   S(x) = w_t * SUM p_tempo(x_i) + w_r * SUM p_sala(x_i) + w_d * SUM pen_c * v_c(x)
 *   H(x) = SUM_{c em C_r} v_c(x)  +  ConflitosDeSala(x)
 * </pre>
 *
 * <p>onde Ocio(x) e a ociosidade — soma, por coorte, dia e semana, das lacunas de relogio entre
 * aulas consecutivas; C_r e C_s sao as restricoes de distribuicao rigidas e suaves; v_c e a
 * contagem de violacoes da secao 3.5 da ITC 2019; w_t, w_r, w_d sao os pesos de
 * {@code <optimization>} (secao 3.6).
 *
 * <p>M e o <b>fator de dominancia</b>: escolhido de modo que M &gt; sup(W_o*Ocio + S), induz a
 * ordem lexicografica "viabilidade antes de qualidade" sobre um escalar unico. E a penalizacao
 * estatica de alta magnitude discutida por RICHARDSON et al. (1989) e COELLO COELLO (2002,
 * secao 3.1); a alternativa sem parametro sao as regras de viabilidade de DEB (2000),
 * implementadas em {@link #comparaDeb}.
 *
 * <p>Restricoes <b>unarias</b> nao aparecem em F: foram eliminadas por restricao de dominio em
 * {@link Instancia#construirDominios()}.
 *
 * <p>Sobre o criterio de alunos da ITC 2019: ele pressupoe <i>student sectioning</i> individual.
 * No modelo de coortes (turma fechada) adotado aqui o agrupamento e dado e o conflito de alunos
 * colapsa em NotOverlap sobre a coorte, por isso o termo {@code student} nao e somado a parte.
 */
public final class Avaliador {

  /** Parametros da funcao objetivo. */
  public static final class Parametros {
    public double pesoOciosidade = 1.0;
    /** Lacunas de ate este tamanho sao intervalos regulares e nao contam. */
    public int folgaTolerada = 3; // 15 min
    /**
     * Lacunas deste tamanho ou maiores sao desconsideradas. O padrao 288 (um dia) significa
     * "contar toda lacuna". Reduzi-lo e uma opcao institucional: p. ex. 30 deixa de contabilizar
     * o almoco. A fronteira entre turnos nao precisa de tratamento especial — M6 termina no slot
     * 150 e T1 comeca no 156, de modo que a lacuna real ja e pequena por construcao.
     */
    public int tetoLacuna = 288;

    public Double fatorDominancia = null; // null => estimado automaticamente
  }

  /** Decomposicao do custo, para a analise de resultados. */
  public static final class Custo {
    public int ociosidade;
    public int violacoesRigidas;
    public int conflitosSala;
    public int penalTempo;
    public int penalSala;
    public int penalDistribuicao;

    public int suave() {
      return penalTempo + penalSala + penalDistribuicao;
    }

    public int duras() {
      return violacoesRigidas + conflitosSala;
    }

    @Override
    public String toString() {
      return String.format(
          "ocio=%d duras=%d (dist=%d sala=%d) suave=%d (t=%d s=%d d=%d)",
          ociosidade, duras(), violacoesRigidas, conflitosSala,
          suave(), penalTempo, penalSala, penalDistribuicao);
    }
  }

  private record Grupo(Restricao r, int[] indices) {}

  public final Instancia inst;
  public final List<List<Alelo>> dominios;
  public final Parametros params;
  public final double m;

  private final List<Grupo> rigidas = new ArrayList<>();
  private final List<Grupo> suaves = new ArrayList<>();
  private final Map<String, int[]> coortes = new LinkedHashMap<>();
  private final int[] comSala;

  public Avaliador(
      Instancia inst,
      List<List<Alelo>> dominios,
      Map<String, List<String>> coortes,
      Parametros params) {
    this.inst = inst;
    this.dominios = dominios;
    this.params = params;

    for (Restricao r : inst.restricoes) {
      int[] idx = indices(r.aulas);
      if (r.rigida) {
        rigidas.add(new Grupo(r, idx));
      } else if (r.penalidade > 0) {
        suaves.add(new Grupo(r, idx));
      }
    }
    for (Map.Entry<String, List<String>> e : coortes.entrySet()) {
      this.coortes.put(e.getKey(), indices(e.getValue()));
    }
    List<Integer> cs = new ArrayList<>();
    for (int i = 0; i < inst.nAulas(); i++) {
      if (inst.aulas.get(inst.ordemAulas.get(i)).precisaSala) {
        cs.add(i);
      }
    }
    this.comSala = cs.stream().mapToInt(Integer::intValue).toArray();
    this.m = params.fatorDominancia != null ? params.fatorDominancia : estimarDominancia();
  }

  private int[] indices(List<String> ids) {
    List<Integer> out = new ArrayList<>();
    for (String a : ids) {
      int i = inst.indiceDe(a);
      if (i >= 0) {
        out.add(i);
      }
    }
    return out.stream().mapToInt(Integer::intValue).toArray();
  }

  /** Cota superior grosseira de W_o*Ocio + S, garantindo dominancia. */
  private double estimarDominancia() {
    long maxT = 0;
    long maxS = 0;
    for (List<Alelo> d : dominios) {
      int t = 0;
      int s = 0;
      for (Alelo a : d) {
        t = Math.max(t, a.penalTempo());
        s = Math.max(s, a.penalSala());
      }
      maxT += t;
      maxS += s;
    }
    long maxD = 0;
    for (Grupo g : suaves) {
      int n = g.indices().length;
      maxD += (long) g.r().penalidade * Math.max(1, n * (n - 1) / 2);
    }
    double maxO =
        params.pesoOciosidade
            * params.tetoLacuna
            * Math.max(1, coortes.size())
            * inst.nrDias
            * inst.nrSemanas;
    return 1.0
        + maxO
        + inst.pesoTempo * maxT
        + inst.pesoSala * maxS
        + (double) inst.pesoDistribuicao * maxD;
  }

  public Alelo[] decodificar(int[] ind) {
    Alelo[] at = new Alelo[ind.length];
    for (int i = 0; i < ind.length; i++) {
      at[i] = dominios.get(i).get(ind[i]);
    }
    return at;
  }

  /** Soma das lacunas de relogio entre aulas consecutivas de cada coorte, por dia e semana. */
  public int ociosidade(Alelo[] at) {
    int total = 0;
    for (int[] ids : coortes.values()) {
      for (int w = 0; w < inst.nrSemanas; w++) {
        for (int d = 0; d < inst.nrDias; d++) {
          List<int[]> ivs = new ArrayList<>();
          for (int i : ids) {
            var t = at[i].tempo();
            if ((t.dias() & (1 << d)) != 0 && (t.semanas() & (1 << w)) != 0) {
              ivs.add(new int[] {t.inicio(), t.fim()});
            }
          }
          if (ivs.size() < 2) {
            continue;
          }
          ivs.sort(
              (x, y) -> x[0] != y[0] ? Integer.compare(x[0], y[0]) : Integer.compare(x[1], y[1]));
          int fim = ivs.get(0)[1];
          for (int k = 1; k < ivs.size(); k++) {
            int lacuna = ivs.get(k)[0] - fim;
            if (lacuna > params.folgaTolerada && lacuna < params.tetoLacuna) {
              total += lacuna;
            }
            fim = Math.max(fim, ivs.get(k)[1]);
          }
        }
      }
    }
    return total / Math.max(1, inst.nrSemanas);
  }

  /** Duas aulas na mesma sala em tempos sobrepostos: restricao rigida implicita da ITC. */
  public int conflitosDeSala(Alelo[] at) {
    Map<String, List<Integer>> porSala = new HashMap<>();
    for (int i : comSala) {
      porSala.computeIfAbsent(at[i].sala(), k -> new ArrayList<>()).add(i);
    }
    int v = 0;
    for (List<Integer> ids : porSala.values()) {
      for (int a = 0; a < ids.size(); a++) {
        for (int b = a + 1; b < ids.size(); b++) {
          if (at[ids.get(a)].tempo().sobrepoe(at[ids.get(b)].tempo())) {
            v++;
          }
        }
      }
    }
    return v;
  }

  public Custo custo(int[] ind) {
    Alelo[] at = decodificar(ind);
    Custo c = new Custo();
    c.ociosidade = ociosidade(at);
    c.conflitosSala = conflitosDeSala(at);
    for (Grupo g : rigidas) {
      c.violacoesRigidas += Restricoes.violacoes(g.r(), sub(at, g.indices()), inst);
    }
    for (Grupo g : suaves) {
      int v = Restricoes.violacoes(g.r(), sub(at, g.indices()), inst);
      if (v > 0) {
        int p = g.r().penalidade * v;
        if (Restricoes.dividePorSemanas(g.r().tipo)) {
          p /= Math.max(1, inst.nrSemanas);
        }
        c.penalDistribuicao += p;
      }
    }
    for (Alelo a : at) {
      c.penalTempo += a.penalTempo();
      c.penalSala += a.penalSala();
    }
    return c;
  }

  private static Alelo[] sub(Alelo[] at, int[] idx) {
    Alelo[] out = new Alelo[idx.length];
    for (int i = 0; i < idx.length; i++) {
      out[i] = at[idx[i]];
    }
    return out;
  }

  public double escalar(Custo c) {
    double suave =
        (double) inst.pesoTempo * c.penalTempo
            + (double) inst.pesoSala * c.penalSala
            + (double) inst.pesoDistribuicao * c.penalDistribuicao;
    return params.pesoOciosidade * c.ociosidade + m * c.duras() + suave;
  }

  public double avaliar(int[] ind) {
    return escalar(custo(ind));
  }

  /**
   * Comparacao sem parametro de penalizacao (DEB, 2000): viaveis antes de inviaveis; entre
   * inviaveis, menor violacao; entre viaveis, menor objetivo. Devolve valor negativo se
   * {@code a} for melhor.
   */
  public int comparaDeb(int[] a, int[] b) {
    Custo ca = custo(a);
    Custo cb = custo(b);
    if (ca.duras() != cb.duras()) {
      return Integer.compare(ca.duras(), cb.duras());
    }
    if (ca.duras() > 0) {
      return 0;
    }
    return Double.compare(objetivo(ca), objetivo(cb));
  }

  private double objetivo(Custo c) {
    return params.pesoOciosidade * c.ociosidade
        + (double) inst.pesoTempo * c.penalTempo
        + (double) inst.pesoSala * c.penalSala
        + (double) inst.pesoDistribuicao * c.penalDistribuicao;
  }

  /**
   * Deriva coortes dos grupos rigidos de NotOverlap / SameAttendees. Fundamento: no modelo
   * ITC 2019 o vinculo "mesmo publico" e justamente o que essas duas restricoes codificam
   * (secao 4.2 do artigo, sobre a traducao de professores e turmas).
   */
  public static Map<String, List<String>> coortesDeRestricoes(Instancia inst) {
    Map<String, List<String>> out = new LinkedHashMap<>();
    for (int k = 0; k < inst.restricoes.size(); k++) {
      Restricao r = inst.restricoes.get(k);
      if (r.rigida
          && (r.tipo.equals("NotOverlap") || r.tipo.equals("SameAttendees"))
          && r.aulas.size() > 1) {
        out.put(r.tipo + "#" + k, new ArrayList<>(r.aulas));
      }
    }
    return out;
  }
}
