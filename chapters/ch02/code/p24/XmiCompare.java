// Section 2.4. Semantic comparison of two XMI models with EMF Compare (from the Papyrus distribution).
// EMF Compare matches elements by xmi:id and, if absent or different, by content.
//
// Usage: java XmiCompare <old.uml> <new.uml>
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.compare.Comparison;
import org.eclipse.emf.compare.Diff;
import org.eclipse.emf.compare.EMFCompare;
import org.eclipse.emf.compare.scope.DefaultComparisonScope;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class XmiCompare {
    static ResourceSet load(String file) {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        rs.getResource(URI.createFileURI(Path.of(file).toAbsolutePath().toString()), true);
        return rs;
    }

    public static void main(String[] args) {
        ResourceSet left = load(args[1]), right = load(args[0]);
        Comparison c = EMFCompare.builder().build().compare(new DefaultComparisonScope(left, right, null));
        Map<String, Integer> kinds = new TreeMap<>();
        for (Diff d : c.getDifferences())
            kinds.merge(d.getKind().getName() + " " + d.eClass().getName(), 1, Integer::sum);
        System.out.printf("EMF Compare: %s → %s: differences %d%n", Path.of(args[0]).getFileName(),
                Path.of(args[1]).getFileName(), c.getDifferences().size());
        kinds.forEach((k, v) -> System.out.printf("   %-34s %d%n", k, v));
    }
}
