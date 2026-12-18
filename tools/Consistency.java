import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.util.AutoIRIMapper;
import org.semanticweb.owlapi.model.IRI;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.reasoner.*;
import java.io.File;

public class Consistency {
  public static void main(String[] a) throws Exception {
    OWLOntologyManager m = OWLManager.createOWLOntologyManager();
    String base = a[0];
    m.getIRIMappers().add(new org.semanticweb.owlapi.util.SimpleIRIMapper(IRI.create("http://purl.obolibrary.org/obo/bfo/2020/bfo.owl"), IRI.create(new File(base+"/imports/bfo-2020.owl"))));
    m.getIRIMappers().add(new org.semanticweb.owlapi.util.SimpleIRIMapper(IRI.create("https://w3id.org/csp-o/imports/iof-import.owl"), IRI.create(new File(base+"/imports/iof-import.owl"))));
    m.getIRIMappers().add(new org.semanticweb.owlapi.util.SimpleIRIMapper(IRI.create("https://w3id.org/csp-o"), IRI.create(new File(base+"/csp-o-core.ttl"))));
    m.getIRIMappers().add(new org.semanticweb.owlapi.util.SimpleIRIMapper(IRI.create("https://w3id.org/csp-o/align"), IRI.create(new File(base+"/csp-o-align.ttl"))));
    OWLOntology o = m.loadOntologyFromOntologyDocument(new File(a[1]));
    long t=System.currentTimeMillis();
    org.semanticweb.HermiT.Configuration c = new org.semanticweb.HermiT.Configuration();
    OWLReasoner r = new ReasonerFactory().createReasoner(o, c);
    boolean cons = r.isConsistent();
    System.out.println("consistent=" + cons + " time=" + (System.currentTimeMillis()-t) + "ms axioms=" + o.getAxiomCount(org.semanticweb.owlapi.model.parameters.Imports.INCLUDED));
    if (a.length > 2 && cons) {
      // optional: query specific inferences
      OWLDataFactory df = m.getOWLDataFactory();
      for (int i=2;i<a.length;i++) {
        String[] q = a[i].split("\\|");
        if (q[0].equals("types")) {
          OWLNamedIndividual ind = df.getOWLNamedIndividual(IRI.create(q[1]));
          long t2=System.currentTimeMillis();
          System.out.println("types " + q[1].replaceAll(".*#","") + " -> " + r.getTypes(ind, false).getFlattened().stream().map(x->x.getIRI().getShortForm()).sorted().toList() + " (" + (System.currentTimeMillis()-t2) + "ms)");
        } else if (q[0].equals("prop")) {
          OWLNamedIndividual ind = df.getOWLNamedIndividual(IRI.create(q[1]));
          OWLObjectProperty p = df.getOWLObjectProperty(IRI.create(q[2]));
          long t2=System.currentTimeMillis();
          System.out.println("prop " + q[1].replaceAll(".*#","") + " " + q[2].replaceAll(".*[#/]","") + " -> " + r.getObjectPropertyValues(ind, p).getFlattened().stream().map(x->x.getIRI().getShortForm()).sorted().toList() + " (" + (System.currentTimeMillis()-t2) + "ms)");
        }
      }
    }
    r.dispose();
  }
}
