package br.cefetmg.tupc;

import br.cefetmg.tupc.Modelo.Aula;
import br.cefetmg.tupc.Modelo.Bits;
import br.cefetmg.tupc.Modelo.OpcaoSala;
import br.cefetmg.tupc.Modelo.OpcaoTempo;
import br.cefetmg.tupc.Modelo.Restricao;
import br.cefetmg.tupc.Modelo.Sala;
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

/**
 * Leitor do XML de instancia da ITC 2019 (MULLER; RUDOVA; MULLEROVA, 2018, secao 3 e Apendice).
 *
 * <p>Usa DOM (javax.xml.parsers), suficiente para instancias de porte institucional. O
 * processamento de entidades externas e desabilitado (defesa contra XXE), pratica exigida ao
 * ler XML de terceiros.
 */
public final class LeitorITC {

  private static final Pattern RE_TIPO =
      Pattern.compile("^([A-Za-z]+)(?:\\(([-0-9,\\s]*)\\))?$");

  private LeitorITC() {}

  public static Instancia ler(String caminho) throws Exception {
    DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
    f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", false);
    f.setFeature("http://xml.org/sax/features/external-general-entities", false);
    f.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
    f.setExpandEntityReferences(false);
    DocumentBuilder b = f.newDocumentBuilder();
    b.setEntityResolver((pid, sid) -> new org.xml.sax.InputSource(new java.io.StringReader("")));
    Document doc = b.parse(new File(caminho));
    Element raiz = doc.getDocumentElement();
    if (!"problem".equals(raiz.getTagName())) {
      throw new IllegalArgumentException("raiz do XML deve ser <problem>");
    }

    Instancia inst = new Instancia();
    inst.nome = attr(raiz, "name", "sem-nome");
    inst.nrDias = inteiro(raiz, "nrDays", 7);
    inst.nrSemanas = inteiro(raiz, "nrWeeks", 1);
    inst.slotsPorDia = inteiro(raiz, "slotsPerDay", 288);

    Element opt = primeiro(raiz, "optimization");
    if (opt != null) {
      inst.pesoTempo = inteiro(opt, "time", 1);
      inst.pesoSala = inteiro(opt, "room", 1);
      inst.pesoDistribuicao = inteiro(opt, "distribution", 1);
      inst.pesoAluno = inteiro(opt, "student", 1);
    }

    // ------------------------------------------------------------------ salas
    Element rooms = primeiro(raiz, "rooms");
    if (rooms != null) {
      for (Element r : filhos(rooms, "room")) {
        Sala s = new Sala(attr(r, "id", ""), inteiro(r, "capacity", 0));
        for (Element u : filhos(r, "unavailable")) {
          s.indisponibilidades.add(tempo(u));
        }
        for (Element t : filhos(r, "travel")) {
          s.deslocamento.put(attr(t, "room", ""), inteiro(t, "value", 0));
        }
        inst.salas.put(s.id, s);
      }
      // deslocamentos sao simetricos e listados so em um dos lados (secao 3.2)
      for (Sala s : new ArrayList<>(inst.salas.values())) {
        for (Map.Entry<String, Integer> e : new ArrayList<>(s.deslocamento.entrySet())) {
          Sala o = inst.salas.get(e.getKey());
          if (o != null) {
            o.deslocamento.putIfAbsent(s.id, e.getValue());
          }
        }
      }
    }

    // ------------------------------------------------------------------ aulas
    Element courses = primeiro(raiz, "courses");
    if (courses != null) {
      for (Element c : filhos(courses, "course")) {
        String cid = attr(c, "id", "");
        for (Element cfg : filhos(c, "config")) {
          String gid = attr(cfg, "id", "");
          for (Element sp : filhos(cfg, "subpart")) {
            String spid = attr(sp, "id", "");
            for (Element cl : filhos(sp, "class")) {
              Aula a = new Aula(attr(cl, "id", ""));
              a.limite = inteiro(cl, "limit", 0);
              a.pai = cl.hasAttribute("parent") ? cl.getAttribute("parent") : null;
              a.curso = cid;
              a.config = gid;
              a.subparte = spid;
              a.precisaSala = booleano(cl, "room", true);
              for (Element t : filhos(cl, "time")) {
                a.tempos.add(tempo(t));
              }
              List<OpcaoSala> ops = new ArrayList<>();
              for (Element r : filhos(cl, "room")) {
                ops.add(new OpcaoSala(attr(r, "id", ""), inteiro(r, "penalty", 0)));
              }
              a.salas = ops;
              if (ops.isEmpty()) {
                a.precisaSala = false;
              }
              a.indice = inst.ordemAulas.size();
              inst.aulas.put(a.id, a);
              inst.ordemAulas.add(a.id);
            }
          }
        }
      }
    }

    // ------------------------------------------------------------- restricoes
    Element dists = primeiro(raiz, "distributions");
    if (dists != null) {
      for (Element d : filhos(dists, "distribution")) {
        Matcher m = RE_TIPO.matcher(attr(d, "type", "").trim());
        if (!m.matches()) {
          throw new IllegalArgumentException("tipo nao reconhecido: " + attr(d, "type", ""));
        }
        String nome = m.group(1);
        String args = m.group(2);
        int[] params;
        if (args == null || args.isBlank()) {
          params = new int[0];
        } else {
          String[] partes = args.split(",");
          params = new int[partes.length];
          for (int i = 0; i < partes.length; i++) {
            params[i] = Integer.parseInt(partes[i].trim());
          }
        }
        boolean rigida = booleano(d, "required", false);
        List<String> ids = new ArrayList<>();
        for (Element c : filhos(d, "class")) {
          ids.add(attr(c, "id", ""));
        }
        inst.restricoes.add(
            new Restricao(nome, params, rigida, rigida ? 0 : inteiro(d, "penalty", 0), ids));
      }
    }

    // ------------------------------------------------------------- estudantes
    Element studs = primeiro(raiz, "students");
    if (studs != null) {
      for (Element st : filhos(studs, "student")) {
        List<String> cursos = new ArrayList<>();
        for (Element c : filhos(st, "course")) {
          cursos.add(attr(c, "id", ""));
        }
        inst.estudantes.put(attr(st, "id", ""), cursos);
      }
    }
    return inst;
  }

  // ------------------------------------------------------------------ helpers

  private static OpcaoTempo tempo(Element el) {
    return new OpcaoTempo(
        Bits.paraMascara(attr(el, "days", "")),
        inteiro(el, "start", 0),
        inteiro(el, "length", 0),
        Bits.paraMascara(attr(el, "weeks", "")),
        inteiro(el, "penalty", 0));
  }

  private static String attr(Element el, String n, String padrao) {
    return el.hasAttribute(n) ? el.getAttribute(n) : padrao;
  }

  private static int inteiro(Element el, String n, int padrao) {
    return el.hasAttribute(n) ? Integer.parseInt(el.getAttribute(n).trim()) : padrao;
  }

  private static boolean booleano(Element el, String n, boolean padrao) {
    if (!el.hasAttribute(n)) {
      return padrao;
    }
    String v = el.getAttribute(n).trim().toLowerCase();
    return v.equals("true") || v.equals("1") || v.equals("yes");
  }

  /** Filhos diretos com a tag dada (nao usa getElementsByTagName, que e recursivo). */
  private static List<Element> filhos(Element pai, String tag) {
    List<Element> out = new ArrayList<>();
    NodeList ns = pai.getChildNodes();
    for (int i = 0; i < ns.getLength(); i++) {
      Node n = ns.item(i);
      if (n.getNodeType() == Node.ELEMENT_NODE && tag.equals(n.getNodeName())) {
        out.add((Element) n);
      }
    }
    return out;
  }

  private static Element primeiro(Element pai, String tag) {
    List<Element> f = filhos(pai, tag);
    return f.isEmpty() ? null : f.get(0);
  }
}
