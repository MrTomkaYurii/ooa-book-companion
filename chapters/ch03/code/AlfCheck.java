// Підрозділ 3.3. Розбір текстів мовою ALF парсером Papyrus (Xtext, без графічного інтерфейсу).
// Використання: java AlfCheck <файл.alf> [<файл.alf> ...]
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
            System.out.printf("%s: рядків %d; синтаксичних помилок %d%n", Path.of(f).getFileName(),
                    Files.readAllLines(Path.of(f)).size(), r.getErrors().size());
            r.getErrors().stream().limit(5).forEach(e -> System.out.println("   рядок " + e.getLine() + ": " + e.getMessage()));
        }
    }
}
