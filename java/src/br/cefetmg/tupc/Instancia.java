package br.cefetmg.tupc;

import br.cefetmg.tupc.Modelo.Alelo;
import br.cefetmg.tupc.Modelo.Aula;
import br.cefetmg.tupc.Modelo.OpcaoSala;
import br.cefetmg.tupc.Modelo.OpcaoTempo;
import br.cefetmg.tupc.Modelo.Restricao;
import br.cefetmg.tupc.Modelo.Sala;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Instancia do problema e construcao dos dominios.
 *
 * <p><b>Representacao adotada.</b> Codificacao direta (BURKE; ELLIMAN; WEARE, 1994;
 * LEWIS, 2008): cada gene corresponde a uma aula e seu alelo e o indice de um par
 * (opcao de tempo, opcao de sala) dentro do dominio pre-computado daquela aula:
 *
 * <pre>  x = (g_1, ..., g_n),  g_i em {0, ..., |D_i| - 1}</pre>
 *
 * <p>Consequencias: (1) toda restricao <i>unaria</i> (tempo permitido, sala permitida, sala
 * disponivel naquele horario) e satisfeita por construcao — tecnica de restricao de dominio /
 * preservacao de viabilidade, indicada quando a restricao e local a um gene, em vez de
 * penalizacao na aptidao (MICHALEWICZ, 1996, cap. 15; COELLO COELLO, 2002, secao 3.2); o
 * operador de mutacao sorteia dentro de D_i, tornando a viabilidade unaria invariante da busca.
 * (2) Restam para a funcao de aptidao apenas as restricoes <i>n-arias</i>.
 */
public final class Instancia {

  public String nome = "sem-nome";
  public int nrDias = 7;
  public int nrSemanas = 1;
  public int slotsPorDia = 288;

  public int pesoTempo = 1;
  public int pesoSala = 1;
  public int pesoDistribuicao = 1;
  public int pesoAluno = 1;

  public final Map<String, Sala> salas = new LinkedHashMap<>();
  public final Map<String, Aula> aulas = new LinkedHashMap<>();
  public final List<String> ordemAulas = new ArrayList<>();
  public final List<Restricao> restricoes = new ArrayList<>();
  public final Map<String, List<String>> estudantes = new LinkedHashMap<>();

  public int nAulas() {
    return ordemAulas.size();
  }

  public int indiceDe(String idAula) {
    Aula a = aulas.get(idAula);
    return a == null ? -1 : a.indice;
  }

  /** Constroi, para cada aula na ordem de {@link #ordemAulas}, a lista de alelos validos. */
  public List<List<Alelo>> construirDominios() {
    List<List<Alelo>> dominios = new ArrayList<>(ordemAulas.size());
    for (String aid : ordemAulas) {
      Aula a = aulas.get(aid);
      List<Alelo> d = new ArrayList<>();
      List<OpcaoSala> opcoes =
          a.precisaSala && !a.salas.isEmpty() ? a.salas : List.of(new OpcaoSala("", 0));
      for (OpcaoTempo t : a.tempos) {
        for (OpcaoSala os : opcoes) {
          if (!os.sala().isEmpty()) {
            Sala s = salas.get(os.sala());
            if (s == null || s.indisponivelEm(t)) {
              continue; // poda: par (tempo, sala) inviavel
            }
          }
          d.add(new Alelo(t, os.sala(), t.penalidade(), os.penalidade()));
        }
      }
      if (d.isEmpty()) {
        throw new IllegalStateException(
            "aula " + aid + " ficou com dominio vazio apos a poda; instancia inviavel");
      }
      dominios.add(d);
    }
    return dominios;
  }

  public String relatorioDominios(List<List<Alelo>> dominios) {
    int min = Integer.MAX_VALUE;
    int max = 0;
    long soma = 0;
    int livres = 0;
    double log10 = 0;
    for (List<Alelo> d : dominios) {
      int t = d.size();
      min = Math.min(min, t);
      max = Math.max(max, t);
      soma += t;
      if (t > 1) {
        livres++;
        log10 += Math.log10(t);
      }
    }
    return String.format(
        "aulas=%d | dominio medio=%.1f | min=%d max=%d | genes livres=%d | "
            + "|espaco de busca| ~ 10^%.0f",
        dominios.size(), (double) soma / dominios.size(), min, max, livres, log10);
  }
}
