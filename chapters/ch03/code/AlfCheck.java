// Section 3.3. Parsing ALF texts with the Papyrus parser (Xtext, without a GUI).
// Usage: java AlfCheck <file.alf> [<file.alf> ...]
import java.nio.file.Files;
import java.nio.file.Path;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.xtext.resource.XtextResourceSet;
import org.eclipse.papyrus.uml.alf.AlfStandaloneSetup;
import com.google.inject.Injector;

public class AlfCheck {
    public static void main(String[] args) throws Exception {
        Injector inj = new AlfStandaloneSetup().createInjectorAndDoEMFRegistration();
        for (String f : args) {
            XtextResourceSet rs = inj.getInstance(XtextResourceSet.class);
            Resource r = rs.createResource(URI.createFileURI(Path.of(f).toAbsolutePath().toString()));
            java.util.Map<Object,Object> opts = new java.util.HashMap<>(rs.getLoadOptions());
            opts.put(org.eclipse.xtext.resource.XtextResource.OPTION_ENCODING, "UTF-8");
            r.load(Files.newInputStream(Path.of(f)), opts);
            System.out.printf("%s: lines %d; syntax errors %d%n", Path.of(f).getFileName(),
                    Files.readAllLines(Path.of(f)).size(), r.getErrors().size());
            r.getErrors().stream().limit(5).forEach(e -> System.out.println("   line " + e.getLine() + ": " + e.getMessage()));
        }
    }
}
