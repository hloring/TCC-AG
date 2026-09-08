package br.cefetmg.tupc;

import br.cefetmg.tupc.Modelo.Alelo;
import br.cefetmg.tupc.Modelo.Bits;
import br.cefetmg.tupc.Modelo.OpcaoTempo;
import br.cefetmg.tupc.Modelo.Restricao;
import br.cefetmg.tupc.Modelo.Sala;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/**
 * Avaliacao das 19 restricoes de distribuicao da ITC 2019.
 *
 * <p>Cada predicado transcreve a formulacao de MULLER, RUDOVA e MULLEROVA (2018), secao 3.5.
 * As restricoes dividem-se em duas familias: as <b>binarizaveis</b>, avaliadas sobre pares de
 * aulas (se M pares violam, a penalidade total e M x penalty); e as <b>agregadas</b>
 * (MaxDays, MaxDayLoad, MaxBreaks, MaxBlock), avaliadas sobre o conjunto inteiro. Para
 * MaxDayLoad, MaxBreaks e MaxBlock, a soma sobre (dia, semana) e multiplicada pela penalidade
 * e so entao dividida (divisao inteira) por nrWeeks.
 *
 * <p>Os metodos devolvem o <i>numero de violacoes</i>, nao a penalidade: a conversao em custo
 * fica em {@link Avaliador}, o que permite reutilizar a mesma contagem no termo rigido e no
 * termo suave.
 */
public final class Restricoes {

  private static final Set<String> AGREGADOS =
      Set.of("MaxDays", "MaxDayLoad", "MaxBreaks", "MaxBlock");

  private Restricoes() {}

  /** Tipos cuja penalidade suave e dividida (divisao inteira) por nrWeeks. */
  public static boolean dividePorSemanas(String tipo) {
    return tipo.equals("MaxDayLoad") || tipo.equals("MaxBreaks") || tipo.equals("MaxBlock");
  }

  /**
   * Numero de violacoes de {@code r} dada a atribuicao {@code at}, onde {@code at[k]}
   * corresponde a {@code r.aulas.get(k)} — a ordem de declaracao importa para Precedence.
   */
  public static int violacoes(Restricao r, Alelo[] at, Instancia inst) {
    if (!AGREGADOS.contains(r.tipo)) {
      int v = 0;
      for (int i = 0; i < at.length; i++) {
        for (int j = i + 1; j < at.length; j++) {
          if (!satisfaz(r.tipo, r.parametros, at[i], at[j], inst)) {
            v++;
          }
        }
      }
      return v;
    }

    switch (r.tipo) {
      case "MaxDays": {
        int d = 0;
        for (Alelo a : at) {
          d |= a.tempo().dias();
        }
        return Math.max(0, Bits.conta(d) - r.parametros[0]);
      }
      case "MaxDayLoad": {
        int s = r.parametros[0];
        int total = 0;
        for (int w = 0; w < inst.nrSemanas; w++) {
          for (int d = 0; d < inst.nrDias; d++) {
            int carga = 0;
            for (Alelo a : at) {
              if (ativo(a.tempo(), d, w)) {
                carga += a.tempo().duracao();
              }
            }
            total += Math.max(0, carga - s);
          }
        }
        return total;
      }
      case "MaxBreaks": {
        int rr = r.parametros[0];
        int s = r.parametros[1];
        int total = 0;
        for (int w = 0; w < inst.nrSemanas; w++) {
          for (int d = 0; d < inst.nrDias; d++) {
            List<int[]> ivs = intervalos(at, d, w);
            if (ivs.isEmpty()) {
              continue;
            }
            total += Math.max(0, mergeBlocks(ivs, s).size() - (rr + 1));
          }
        }
        return total;
      }
      case "MaxBlock": {
        int m = r.parametros[0];
        int s = r.parametros[1];
        int total = 0;
        for (int w = 0; w < inst.nrSemanas; w++) {
          for (int d = 0; d < inst.nrDias; d++) {
            List<int[]> ivs = intervalos(at, d, w);
            if (ivs.isEmpty()) {
              continue;
            }
            for (int[] b : mergeBlocks(ivs, s)) {
              if (b[1] - b[0] > m) {
                total++;
              }
            }
          }
        }
        return total;
      }
      default:
        throw new IllegalArgumentException("tipo nao suportado: " + r.tipo);
    }
  }

  // ------------------------------------------------------------- binarias

  /** {@code true} quando o par SATISFAZ a restricao. */
  private static boolean satisfaz(String tipo, int[] p, Alelo a, Alelo b, Instancia inst) {
    OpcaoTempo ta = a.tempo();
    OpcaoTempo tb = b.tempo();
    switch (tipo) {
      case "SameStart":
        return ta.inicio() == tb.inicio();
      case "SameTime":
        return (ta.inicio() <= tb.inicio() && tb.fim() <= ta.fim())
            || (tb.inicio() <= ta.inicio() && ta.fim() <= tb.fim());
      case "DifferentTime":
        return ta.fim() <= tb.inicio() || tb.fim() <= ta.inicio();
      case "SameDays": {
        int uniao = ta.dias() | tb.dias();
        return uniao == ta.dias() || uniao == tb.dias();
      }
      case "DifferentDays":
        return (ta.dias() & tb.dias()) == 0;
      case "SameWeeks": {
        int uniao = ta.semanas() | tb.semanas();
        return uniao == ta.semanas() || uniao == tb.semanas();
      }
      case "DifferentWeeks":
        return (ta.semanas() & tb.semanas()) == 0;
      case "Overlap":
        return ta.sobrepoe(tb);
      case "NotOverlap":
        return !ta.sobrepoe(tb);
      case "SameRoom":
        return a.sala().equals(b.sala());
      case "DifferentRoom":
        return !a.sala().equals(b.sala());
      case "SameAttendees": {
        if ((ta.dias() & tb.dias()) == 0 || (ta.semanas() & tb.semanas()) == 0) {
          return true;
        }
        int va = 0;
        int vb = 0;
        if (!a.sala().isEmpty() && !b.sala().isEmpty()) {
          Sala sa = inst.salas.get(a.sala());
          Sala sb = inst.salas.get(b.sala());
          va = sa == null ? 0 : sa.viagemAte(b.sala());
          vb = sb == null ? 0 : sb.viagemAte(a.sala());
        }
        return ta.fim() + va <= tb.inicio() || tb.fim() + vb <= ta.inicio();
      }
      case "Precedence": {
        int fa = Bits.primeiro(ta.semanas());
        int fb = Bits.primeiro(tb.semanas());
        if (fa != fb) {
          return fa < fb;
        }
        int da = Bits.primeiro(ta.dias());
        int db = Bits.primeiro(tb.dias());
        if (da != db) {
          return da < db;
        }
        return ta.fim() <= tb.inicio();
      }
      case "WorkDay": {
        if ((ta.dias() & tb.dias()) == 0 || (ta.semanas() & tb.semanas()) == 0) {
          return true;
        }
        return Math.max(ta.fim(), tb.fim()) - Math.min(ta.inicio(), tb.inicio()) <= p[0];
      }
      case "MinGap": {
        if ((ta.dias() & tb.dias()) == 0 || (ta.semanas() & tb.semanas()) == 0) {
          return true;
        }
        return ta.fim() + p[0] <= tb.inicio() || tb.fim() + p[0] <= ta.inicio();
      }
      default:
        throw new IllegalArgumentException("tipo nao suportado: " + tipo);
    }
  }

  // -------------------------------------------------------------- blocos

  private static boolean ativo(OpcaoTempo t, int d, int w) {
    return (t.dias() & (1 << d)) != 0 && (t.semanas() & (1 << w)) != 0;
  }

  private static List<int[]> intervalos(Alelo[] at, int d, int w) {
    List<int[]> ivs = new ArrayList<>();
    for (Alelo a : at) {
      if (ativo(a.tempo(), d, w)) {
        ivs.add(new int[] {a.tempo().inicio(), a.tempo().fim()});
      }
    }
    return ivs;
  }

  /** MergeBlocks do artigo: funde intervalos separados por no maximo S slots. */
  public static List<int[]> mergeBlocks(List<int[]> ivs, int s) {
    List<int[]> ord = new ArrayList<>(ivs);
    ord.sort((x, y) -> x[0] != y[0] ? Integer.compare(x[0], y[0]) : Integer.compare(x[1], y[1]));
    List<int[]> out = new ArrayList<>();
    for (int[] iv : ord) {
      if (!out.isEmpty() && out.get(out.size() - 1)[1] + s > iv[0]) {
        int[] ult = out.get(out.size() - 1);
        ult[1] = Math.max(ult[1], iv[1]);
      } else {
        out.add(new int[] {iv[0], iv[1]});
      }
    }
    return out;
  }
}
