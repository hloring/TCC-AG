package br.cefetmg.tupc;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Modelo de dados da instancia ITC 2019.
 *
 * <p>Referencia normativa: MULLER, T.; RUDOVA, H.; MULLEROVA, Z. "University course
 * timetabling and International Timetabling Competition 2019". PATAT 2018, secoes 3.1 a 3.6.
 *
 * <p>Convencoes do formato: um slot equivale a 5 minutos contados da meia-noite
 * (slotsPerDay = 288); {@code days} e {@code weeks} sao bitstrings cujo bit de indice 0 e
 * segunda-feira / primeira semana; duas aulas se sobrepoem se e somente se compartilham ao
 * menos uma semana, ao menos um dia e tem intersecao no intervalo [start, start+length).
 *
 * <p>Como {@code start} ja e um indice absoluto de tempo real, toda aritmetica de intervalo,
 * span e ociosidade feita sobre slots e aritmetica de relogio. Isso resolve automaticamente a
 * nao contiguidade entre turnos: a diferenca start(k+1) - fim(k) e o intervalo real em slots,
 * nao um salto de indice de periodo.
 */
public final class Modelo {

  private Modelo() {}

  /** Utilitarios de bitstring. */
  public static final class Bits {
    private Bits() {}

    /** Converte a bitstring do XML em inteiro; indice 0 da string vira o bit 0. */
    public static int paraMascara(String s) {
      int m = 0;
      for (int i = 0; i < s.length(); i++) {
        if (s.charAt(i) == '1') {
          m |= 1 << i;
        }
      }
      return m;
    }

    /** Inverso de {@link #paraMascara}, com {@code n} posicoes. */
    public static String paraTexto(int m, int n) {
      StringBuilder sb = new StringBuilder(n);
      for (int i = 0; i < n; i++) {
        sb.append(((m >> i) & 1) == 1 ? '1' : '0');
      }
      return sb.toString();
    }

    /** Funcao first(x) do artigo: indice do primeiro bit nao nulo, ou -1. */
    public static int primeiro(int m) {
      return m == 0 ? -1 : Integer.numberOfTrailingZeros(m);
    }

    /** Funcao countNonzeroBits(x) do artigo. */
    public static int conta(int m) {
      return Integer.bitCount(m);
    }
  }

  /** Elemento {@code <time>} de uma {@code <class>} ou {@code <unavailable>} de uma sala. */
  public record OpcaoTempo(int dias, int inicio, int duracao, int semanas, int penalidade) {

    public int fim() {
      return inicio + duracao;
    }

    /** Sobreposicao temporal segundo a secao 3.1 do artigo. */
    public boolean sobrepoe(OpcaoTempo o) {
      return (dias & o.dias) != 0
          && (semanas & o.semanas) != 0
          && inicio < o.fim()
          && o.inicio < fim();
    }
  }

  /** Elemento {@code <room>} dentro de uma {@code <class>}. */
  public record OpcaoSala(String sala, int penalidade) {}

  /** Elemento {@code <room>} de {@code <rooms>}. */
  public static final class Sala {
    public final String id;
    public final int capacidade;
    public final List<OpcaoTempo> indisponibilidades = new ArrayList<>();
    public final Map<String, Integer> deslocamento = new HashMap<>();

    public Sala(String id, int capacidade) {
      this.id = id;
      this.capacidade = capacidade;
    }

    public boolean indisponivelEm(OpcaoTempo t) {
      for (OpcaoTempo u : indisponibilidades) {
        if (t.sobrepoe(u)) {
          return true;
        }
      }
      return false;
    }

    public int viagemAte(String outra) {
      return id.equals(outra) ? 0 : deslocamento.getOrDefault(outra, 0);
    }
  }

  /** Elemento {@code <class>}: a unidade a ser alocada. */
  public static final class Aula {
    public final String id;
    public int limite;
    public String pai;
    public String curso = "";
    public String config = "";
    public String subparte = "";
    public boolean precisaSala = true;
    public final List<OpcaoTempo> tempos = new ArrayList<>();
    public List<OpcaoSala> salas = new ArrayList<>();
    public int indice = -1;

    public Aula(String id) {
      this.id = id;
    }
  }

  /**
   * Elemento {@code <distribution>}. O campo {@code tipo} guarda o nome puro
   * ("MaxBreaks") e {@code parametros} os inteiros entre parenteses.
   */
  public static final class Restricao {
    public final String tipo;
    public final int[] parametros;
    public final boolean rigida;
    public final int penalidade;
    public final List<String> aulas;

    public Restricao(
        String tipo, int[] parametros, boolean rigida, int penalidade, List<String> aulas) {
      this.tipo = tipo;
      this.parametros = parametros;
      this.rigida = rigida;
      this.penalidade = penalidade;
      this.aulas = aulas;
    }
  }

  /**
   * Um valor possivel para um gene: atribuicao completa (tempo + sala) de uma aula.
   * O dominio de cada aula e a lista de alelos admissiveis.
   */
  public record Alelo(OpcaoTempo tempo, String sala, int penalTempo, int penalSala) {}
}
