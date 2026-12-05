// Exercise 7.1-1. Rule TC: comparisons = and <> between data type values and between incompatible types.
//
//   java OclEqCheck <model.ecore> <jobs.txt> <DataType,DataType,…>
//
// The jobs file has the same format as for OclTypeCheck.java. Constraints that fail the type check
// cannot be traversed (there is no expression tree) — they are printed separately.
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import org.eclipse.emf.common.util.TreeIterator;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.xmi.impl.EcoreResourceFactoryImpl;
import org.eclipse.ocl.OCLInput;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.ecore.OperationCallExp;
import org.eclipse.ocl.ecore.OCLExpression;

public class OclEqCheck {
    static final Set<String> NUMERIC = Set.of("Integer", "Real", "UnlimitedNatural");

    static boolean conforms(EClassifier a, EClassifier b) {
        if (a == b || a.getName().equals(b.getName())) return true;
        if (NUMERIC.contains(a.getName()) && NUMERIC.contains(b.getName())) return true;
        if (a instanceof EClass x && b instanceof EClass y) return y.isSuperTypeOf(x) || x.isSuperTypeOf(y);
        return false;
    }

    public static void main(String[] args) throws Exception {
        ResourceSet rs = new ResourceSetImpl();
        rs.getResourceFactoryRegistry().getExtensionToFactoryMap().put("ecore", new EcoreResourceFactoryImpl());
        Resource r = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        EPackage pk = (EPackage) r.getContents().get(0);
        EPackage.Registry.INSTANCE.put(pk.getNsURI(), pk);
        Set<String> dataTypes = Set.of(args[2].split(","));
        String all = Files.readString(Path.of(args[1])).replace("\r\n", "\n");
        int parsed = 0, comparisons = 0;
        Set<String> found = new LinkedHashSet<>();
        List<String> skipped = new ArrayList<>();
        for (String blk : all.split("\n====\n")) {
            blk = blk.strip();
            if (blk.isEmpty()) continue;
            String name = blk.lines().findFirst().orElse("").replaceFirst("^#\\s*", "");
            String text = blk.substring(blk.indexOf('\n') + 1);
            OCL ocl = OCL.newInstance();
            Constraint c;
            try {
                List<Constraint> cs = ocl.parse(new OCLInput("package " + pk.getName() + "\n" + text + "\nendpackage\n"));
                c = cs.get(cs.size() - 1);
            } catch (Exception ex) {
                skipped.add(name);
                continue;
            }
            parsed++;
            EObject root = (EObject) c.getSpecification().getBodyExpression();
            List<EObject> nodes = new ArrayList<>();
            nodes.add(root);
            for (TreeIterator<EObject> it = root.eAllContents(); it.hasNext(); ) nodes.add(it.next());
            for (EObject node : nodes) {
                if (!(node instanceof OperationCallExp call) || call.getReferredOperation() == null) continue;
                String op = call.getReferredOperation().getName();
                if (!(op.equals("=") || op.equals("<>")) || call.getArgument().isEmpty()) continue;
                comparisons++;
                EClassifier a = (EClassifier) call.getSource().getType();
                EClassifier b = (EClassifier) ((OCLExpression) call.getArgument().get(0)).getType();
                String x = a.getName(), y = b.getName();
                if (x.startsWith("OclVoid") || y.startsWith("OclVoid")) continue;   // comparison with null
                String kind = null;
                if (dataTypes.contains(x) && dataTypes.contains(y) && x.equals(y)) kind = "data type compared by identity";
                else if (!conforms(a, b)) kind = "incompatible types";
                if (kind != null)
                    found.add(name + "\n      " + kind + ": " + call.getSource() + " " + op + " "
                              + call.getArgument().get(0) + "   [" + x + " " + op + " " + y + "]");
            }
        }
        System.out.println("Constraints parsed: " + parsed + ", = and <> comparisons: " + comparisons
                           + ", not parsed (cannot be checked): " + skipped.size());
        for (String f : found) System.out.println("[TC] " + f);
        System.out.println("TC findings: " + found.size());
        for (String s : skipped) System.out.println("  not parsed: " + s);
    }
}
