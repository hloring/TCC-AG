package br.cefetmg.tupc;

import br.cefetmg.tupc.Modelo.Alelo;
import br.cefetmg.tupc.Modelo.Bits;
import br.cefetmg.tupc.Modelo.OpcaoTempo;
import br.cefetmg.tupc.Modelo.Restricao;
import br.cefetmg.tupc.Modelo.Sala;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/**
 * Testes de conformidade com a especificacao da ITC 2019 (secao 3.5 do artigo PATAT 2018).
 * Espelham exatamente os casos da suite Python, o que permite verificar a equivalencia
 * funcional das duas implementacoes.
 *
 * <pre>java -cp out br.cefetmg.tupc.Testes ../dados/instancia_exemplo.xml</pre>
 */
public final class Testes {

  private static int falhas = 0;

  private Testes() {}

  static void checa(boolean cond, String msg) {
    if (cond) {
      System.out.println("  ok   " + msg);
    } else {
      System.out.println("  FALHA " + msg);
      falhas++;
    }
  }

  static Alelo al(String dias, int inicio, int dur) {
    return al(dias, inicio, dur, "1", "R1");
  }

  static Alelo al(String dias, int inicio, int dur, String semanas, String sala) {
    return new Alelo(
        new OpcaoTempo(Bits.paraMascara(dias), inicio, dur, Bits.paraMascara(semanas), 0),
        sala, 0, 0);
  }

  static Instancia inst = new Instancia();

  static int v(String tipo, int[] p, Alelo... at) {
    return Restricoes.violacoes(new Restricao(tipo, p, true, 0, List.of()), at, inst);
  }

  public static void main(String[] args) throws Exception {
    inst.nrDias = 7;
    inst.nrSemanas = 1;

    System.out.println("== bitstrings ==");
    checa(Bits.paraMascara("1010100") == 0b0010101, "bit 0 = segunda-feira");
    checa(Bits.paraTexto(0b0010101, 7).equals("1010100"), "round-trip da bitstring");
    checa(Bits.primeiro(Bits.paraMascara("0010100")) == 2, "first(x) = menor indice");
    checa(Bits.conta(Bits.paraMascara("1010100")) == 3, "countNonzeroBits");

    System.out.println("== sobreposicao (secao 3.1) ==");
    Alelo a = al("1000000", 90, 10);
    Alelo b = al("1000000", 95, 10);
    Alelo c = al("0100000", 95, 10);
    Alelo d = al("1000000", 100, 10);
    checa(a.tempo().sobrepoe(b.tempo()), "mesmo dia e slots cruzados -> sobrepoe");
    checa(!a.tempo().sobrepoe(c.tempo()), "dias disjuntos -> nao sobrepoe");
    checa(!a.tempo().sobrepoe(d.tempo()), "fim == inicio -> nao sobrepoe (meio aberto)");

    System.out.println("== restricoes binarias ==");
    int[] nada = new int[0];
    checa(v("SameStart", nada, a, al("0100000", 90, 20)) == 0, "SameStart ignora dias");
    checa(v("SameStart", nada, a, b) == 1, "SameStart viola com inicio diferente");
    checa(
        v("SameTime", nada, al("1000000", 90, 10), al("1000000", 88, 20)) == 0,
        "SameTime: a mais curta contida na mais longa");
    checa(v("DifferentTime", nada, a, b) == 1, "DifferentTime viola ao cruzar no dia");
    checa(v("DifferentTime", nada, a, d) == 0, "DifferentTime ok se fim <= inicio");
    checa(
        v("SameDays", nada, al("1010100", 90, 10), al("1000100", 90, 10)) == 0,
        "SameDays: subconjunto de dias e valido");
    checa(
        v("SameDays", nada, al("1010000", 90, 10), al("0100000", 90, 10)) == 1,
        "SameDays viola se nao ha inclusao");
    checa(v("DifferentDays", nada, a, c) == 0, "DifferentDays ok com dias disjuntos");
    checa(v("DifferentDays", nada, a, b) == 1, "DifferentDays viola no mesmo dia");
    checa(v("Overlap", nada, a, b) == 0, "Overlap satisfeito quando ha sobreposicao");
    checa(v("NotOverlap", nada, a, b) == 1, "NotOverlap viola quando ha sobreposicao");
    checa(
        v("SameRoom", nada, al("1000000", 90, 10, "1", "X"), al("1000000", 90, 10, "1", "Y")) == 1,
        "SameRoom");
    checa(
        v("DifferentRoom", nada, al("1000000", 90, 10, "1", "X"),
            al("1000000", 90, 10, "1", "X")) == 1,
        "DifferentRoom");
    checa(v("Precedence", nada, a, d) == 0, "Precedence: a antes de d");
    checa(v("Precedence", nada, d, a) == 1, "Precedence viola na ordem invertida");
    checa(
        v("Precedence", nada, al("0100000", 200, 10), al("1000000", 90, 10)) == 1,
        "Precedence compara primeiro o dia");
    checa(v("WorkDay", new int[] {20}, a, d) == 0, "WorkDay(20): span 20 <= 20");
    checa(v("WorkDay", new int[] {19}, a, d) == 1, "WorkDay(19) viola");
    checa(v("MinGap", new int[] {0}, a, d) == 0, "MinGap(0) ok com aulas coladas");
    checa(v("MinGap", new int[] {5}, a, d) == 1, "MinGap(5) viola com lacuna 0");

    System.out.println("== restricoes agregadas ==");
    Alelo[] tresDias = {al("1000000", 90, 10), al("0100000", 90, 10), al("0010000", 90, 10)};
    checa(v("MaxDays", new int[] {3}, tresDias) == 0, "MaxDays(3) com 3 dias");
    checa(v("MaxDays", new int[] {2}, tresDias) == 1, "MaxDays(2): 1 dia excedente");
    Alelo[] mesmaSeg = {al("1000000", 90, 10), al("1000000", 110, 10), al("1000000", 130, 10)};
    checa(v("MaxDayLoad", new int[] {30}, mesmaSeg) == 0, "MaxDayLoad(30): carga 30");
    checa(v("MaxDayLoad", new int[] {25}, mesmaSeg) == 5, "MaxDayLoad(25): 5 slots excedentes");
    List<int[]> merged =
        Restricoes.mergeBlocks(
            List.of(new int[] {90, 100}, new int[] {103, 113}, new int[] {130, 140}), 5);
    checa(
        merged.size() == 2 && merged.get(0)[0] == 90 && merged.get(0)[1] == 113,
        "MergeBlocks funde lacuna < S e separa lacuna >= S");
    checa(v("MaxBreaks", new int[] {2, 5}, mesmaSeg) == 0, "MaxBreaks(2,5): 3 blocos <= R+1");
    checa(v("MaxBreaks", new int[] {1, 5}, mesmaSeg) == 1, "MaxBreaks(1,5): 1 excedente");
    checa(v("MaxBreaks", new int[] {0, 5}, mesmaSeg) == 2, "MaxBreaks(0,5): 2 excedentes");
    checa(v("MaxBreaks", new int[] {0, 15}, mesmaSeg) == 0, "MaxBreaks(0,15): tudo um bloco");
    checa(v("MaxBlock", new int[] {25, 5}, mesmaSeg) == 0, "MaxBlock(25,5): blocos de 10");
    checa(v("MaxBlock", new int[] {25, 15}, mesmaSeg) == 1, "MaxBlock(25,15): bloco de 50 > 25");
    checa(
        v("MaxBlock", new int[] {15, 25}, al("1000000", 90, 10), al("1000000", 105, 10)) == 1,
        "MaxBlock(15,25): bloco de 25 excede 15");

    System.out.println("== SameAttendees com tempo de deslocamento ==");
    Sala sx = new Sala("X", 30);
    Sala sy = new Sala("Y", 30);
    sx.deslocamento.put("Y", 4);
    sy.deslocamento.put("X", 4);
    inst.salas.put("X", sx);
    inst.salas.put("Y", sy);
    Alelo x = al("1000000", 90, 10, "1", "X");
    Alelo y = al("1000000", 102, 10, "1", "Y");
    Alelo z = al("1000000", 104, 10, "1", "Y");
    checa(v("SameAttendees", nada, x, y) == 1, "lacuna 2 < deslocamento 4 -> viola");
    checa(v("SameAttendees", nada, x, z) == 0, "lacuna 4 >= deslocamento 4 -> ok");

    if (args.length == 0) {
      finalizar();
      return;
    }

    System.out.println("== leitor + dominios + ociosidade ==");
    Instancia real = LeitorITC.ler(args[0]);
    List<List<Alelo>> dom = real.construirDominios();
    checa(real.nAulas() == 29, "29 aulas lidas (obtido " + real.nAulas() + ")");
    boolean naoVazio = true;
    boolean semIndisp = true;
    for (List<Alelo> lista : dom) {
      naoVazio &= !lista.isEmpty();
      for (Alelo al : lista) {
        if (!al.sala().isEmpty()) {
          Sala s = real.salas.get(al.sala());
          semIndisp &= s != null && !s.indisponivelEm(al.tempo());
        }
      }
    }
    checa(naoVazio, "nenhum dominio vazio");
    checa(semIndisp, "poda de dominio elimina todo par (tempo, sala) indisponivel");

    Map<String, List<String>> coortes = new LinkedHashMap<>();
    for (String aid : real.ordemAulas) {
      coortes.computeIfAbsent(aid.split("_")[0], k -> new ArrayList<>()).add(aid);
    }
    Avaliador av = new Avaliador(real, dom, coortes, new Avaliador.Parametros());

    Map<String, List<String>> g1 =
        Map.of("g", List.of(real.ordemAulas.get(0), real.ordemAulas.get(1)));
    Avaliador av2 = new Avaliador(real, dom, g1, new Avaliador.Parametros());
    Alelo[] manual = {al("1000000", 84, 20), al("1000000", 130, 20)};
    Alelo[] cheio = new Alelo[real.nAulas()];
    for (int i = 0; i < cheio.length; i++) {
      cheio[i] = dom.get(i).get(0);
    }
    cheio[0] = manual[0];
    cheio[1] = manual[1];
    checa(av2.ociosidade(cheio) == 26, "lacuna M2->M5 = 26 slots (obtido " + av2.ociosidade(cheio) + ")");
    cheio[1] = al("1000000", 107, 20);
    checa(av2.ociosidade(cheio) == 0, "lacuna de 3 slots e intervalo regular");

    Random rng = new Random(0);
    int[] ind = new int[real.nAulas()];
    for (int i = 0; i < ind.length; i++) {
      ind[i] = rng.nextInt(dom.get(i).size());
    }
    Avaliador.Custo custo = av.custo(ind);
    checa(custo.ociosidade >= 0 && custo.duras() >= 0, "custo aleatorio: " + custo);
    checa(av.m > 0, String.format("fator de dominancia M = %.0f", av.m));

    finalizar();
  }

  private static void finalizar() {
    System.out.println();
    if (falhas > 0) {
      System.out.println(falhas + " FALHA(S)");
      System.exit(1);
    }
    System.out.println("todos os testes passaram");
  }
}
