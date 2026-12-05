import org.eclipse.emf.ecore.*;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.helper.OCLHelper;
public class OclProbe {
    public static void main(String[] a) throws Exception {
        EcoreFactory f = EcoreFactory.eINSTANCE;
        EPackage p = f.createEPackage(); p.setName("case_"); p.setNsURI("http://x/case"); p.setNsPrefix("k");
        EClass c = f.createEClass(); c.setName("Позиція"); p.getEClassifiers().add(c);
        EAttribute q = f.createEAttribute(); q.setName("кількість"); q.setEType(EcorePackage.Literals.EINT); c.getEStructuralFeatures().add(q);
        OCL ocl = OCL.newInstance();
        OCLHelper<EClassifier, ?, ?, org.eclipse.ocl.ecore.Constraint> h = ocl.createOCLHelper();
        h.setContext(c);
        for (String e : new String[]{"self.кількість > 0", "self._'кількість' > 0"}) {
            try { h.createInvariant(e); System.out.println("OK: " + e); }
            catch (Exception ex) { System.out.println("ERR: " + e + " -> " + ex.getMessage()); }
        }
        EObject o = p.getEFactoryInstance().create(c); o.eSet(q, 3);
        System.out.println(ocl.check(o, h.createInvariant("self.кількість > 0")));
    }
}
