package br.cefetmg.tupc;

import br.cefetmg.tupc.Modelo.Alelo;
import br.cefetmg.tupc.Modelo.Bits;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Ponto de entrada: le o XML, roda o AG, grava a solucao no formato {@code <solution>} da
 * ITC 2019 (secao 3.6).
 *
 * <pre>
 *   java -cp out br.cefetmg.tupc.Main instancia.xml -o solucao.xml --geracoes 300
 * </pre>
 */
public final class Main {

  private Main() {}

  public static void main(String[] args) throws Exception {
    if (args.length == 0) {
      System.err.println(
          "uso: Main <instancia.xml> [-o saida.xml] [--coortes arq.txt] "
              + "[--populacao N] [--geracoes N] [--pc F] [--pm F] [--torneio N] "
              + "[--elite N] [--semente N] [--peso-ociosidade F] "
              + "[--folga-tolerada N] [--teto-lacuna N] [--historico arq.csv]");
      System.exit(2);
    }

    String entrada = args[0];
    String saida = "solucao.xml";
    String arqCoortes = null;
    String arqHistorico = null;
    AlgoritmoGenetico.Config cfg = new AlgoritmoGenetico.Config();
    Avaliador.Parametros par = new Avaliador.Parametros();

    for (int i = 1; i < args.length - 1; i++) {
      String v = args[i + 1];
      switch (args[i]) {
        case "-o", "--saida" -> saida = v;
        case "--coortes" -> arqCoortes = v;
        case "--historico" -> arqHistorico = v;
        case "--populacao" -> cfg.tamanhoPopulacao = Integer.parseInt(v);
        case "--geracoes" -> cfg.geracoes = Integer.parseInt(v);
        case "--pc" -> cfg.probCruzamento = Double.parseDouble(v);
        case "--pm" -> cfg.probMutacao = Double.parseDouble(v);
        case "--torneio" -> cfg.torneio = Integer.parseInt(v);
        case "--elite" -> cfg.nElite = Integer.parseInt(v);
        case "--semente" -> cfg.semente = Long.parseLong(v);
        case "--peso-ociosidade" -> par.pesoOciosidade = Double.parseDouble(v);
        case "--folga-tolerada" -> par.folgaTolerada = Integer.parseInt(v);
        case "--teto-lacuna" -> par.tetoLacuna = Integer.parseInt(v);
        default -> { }
      }
    }

    Instancia inst = LeitorITC.ler(entrada);
    List<List<Alelo>> dom = inst.construirDominios();
    System.out.println("instancia: " + inst.nome);
    System.out.println(inst.relatorioDominios(dom));

    Map<String, List<String>> coortes =
        arqCoortes != null ? lerCoortes(arqCoortes) : Avaliador.coortesDeRestricoes(inst);
    System.out.println("coortes consideradas na ociosidade: " + coortes.size());

    Avaliador av = new Avaliador(inst, dom, coortes, par);
    System.out.printf("fator de dominancia M = %.0f%n", av.m);

    AlgoritmoGenetico ag = new AlgoritmoGenetico(av, cfg);
    long t0 = System.nanoTime();
    int[] melhor = ag.executar(true);
    double dt = (System.nanoTime() - t0) / 1e9;

    Avaliador.Custo c = av.custo(melhor);
    System.out.printf("%nmelhor solucao em %.1fs%n", dt);
    System.out.println("  " + c);
    System.out.println("  viavel: " + (c.duras() == 0 ? "sim" : "NAO"));

    gravarSolucao(inst, av, melhor, dt, Path.of(saida));
    System.out.println("solucao gravada em " + saida);

    if (arqHistorico != null) {
      try (BufferedWriter w =
          Files.newBufferedWriter(Path.of(arqHistorico), StandardCharsets.UTF_8)) {
        w.write("geracao,melhor,media,pior\n");
        for (var r : ag.historico()) {
          w.write(r.geracao() + "," + r.melhor() + "," + r.media() + "," + r.pior() + "\n");
        }
      }
      System.out.println("historico gravado em " + arqHistorico);
    }
  }

  /** Arquivo de coortes: uma linha por coorte, {@code NOME: id1,id2,...} */
  static Map<String, List<String>> lerCoortes(String caminho) throws Exception {
    Map<String, List<String>> out = new LinkedHashMap<>();
    for (String linha : Files.readAllLines(Path.of(caminho), StandardCharsets.UTF_8)) {
      String l = linha.strip();
      if (l.isEmpty() || l.startsWith("#")) {
        continue;
      }
      int k = l.indexOf(':');
      if (k < 0) {
        continue;
      }
      List<String> ids = new ArrayList<>();
      for (String s : l.substring(k + 1).split(",")) {
        if (!s.isBlank()) {
          ids.add(s.strip());
        }
      }
      out.put(l.substring(0, k).strip(), ids);
    }
    return out;
  }

  static void gravarSolucao(
      Instancia inst, Avaliador av, int[] individuo, double runtime, Path destino)
      throws Exception {
    Alelo[] at = av.decodificar(individuo);
    StringBuilder sb = new StringBuilder();
    sb.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n");
    sb.append("<solution name=\"").append(esc(inst.nome)).append("\" ");
    sb.append(String.format("runtime=\"%.1f\" ", runtime));
    sb.append("cores=\"1\" technique=\"Algoritmo Genetico\" ");
    sb.append("author=\"\" institution=\"CEFET-MG\" country=\"BR\">\n");
    for (int i = 0; i < inst.nAulas(); i++) {
      Alelo a = at[i];
      sb.append("  <class id=\"").append(esc(inst.ordemAulas.get(i))).append("\"");
      sb.append(" days=\"").append(Bits.paraTexto(a.tempo().dias(), inst.nrDias)).append("\"");
      sb.append(" start=\"").append(a.tempo().inicio()).append("\"");
      sb.append(" weeks=\"")
          .append(Bits.paraTexto(a.tempo().semanas(), inst.nrSemanas))
          .append("\"");
      if (!a.sala().isEmpty()) {
        sb.append(" room=\"").append(esc(a.sala())).append("\"");
      }
      sb.append("/>\n");
    }
    sb.append("</solution>\n");
    Files.writeString(destino, sb.toString(), StandardCharsets.UTF_8);
  }

  private static String esc(String s) {
    return s.replace("&", "&amp;").replace("<", "&lt;").replace("\"", "&quot;");
  }
}
