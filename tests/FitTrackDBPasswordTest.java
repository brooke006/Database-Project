import java.io.BufferedReader;
import java.io.InputStreamReader;

public class FitTrackDBPasswordTest {
    // Python produces a fresh synthetic password and hash for this interoperability test.
    public static void main(String[] args) throws Exception {
        BufferedReader input = new BufferedReader(new InputStreamReader(System.in, java.nio.charset.StandardCharsets.UTF_8));
        String password = input.readLine();
        String hash = input.readLine();
        if (!FitTrackDB.verifyPassword(hash, password.toCharArray())) {
            throw new AssertionError("Java could not verify the Python-generated hash");
        }
        if (FitTrackDB.verifyPassword(hash, "wrong".toCharArray())) {
            throw new AssertionError("Java accepted an incorrect password");
        }
        if (FitTrackDB.verifyPassword("legacy plaintext", password.toCharArray())) {
            throw new AssertionError("Java accepted plaintext instead of a hash");
        }
        System.out.println("Java/Python password interoperability: passed");
    }
}
