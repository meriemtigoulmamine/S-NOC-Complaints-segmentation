#!/usr/bin/env bash
# Manual smoke-test script: injects 20 emails of varying difficulty (languages,
# whitelist status, missing fields, bad formats) into the ingester to exercise
# the different workflow paths.
set -e

API="http://localhost:13098/ingest"
SENDER="alaagnt01@gmail.com"

# Helper: POST a single email to the ingester and print the raw response.
inject() {
  local subject="$1"
  local body="$2"
  curl -s -X POST "$API" \
    -H "Content-Type: application/json" \
    -d "{\"requester_email\":\"$SENDER\",\"subject\":\"$subject\",\"body\":\"$body\"}"
  echo ""
}

echo "=== Injecting 20 test emails ==="

# 1 - VPN French - should succeed (needs pos_name in body)
inject "Demande VPN" "Bonjour, j'ai besoin d'un accès VPN pour le POS 12345678 au nom de Boutique Alaa. Merci."

# 2 - OTP English - should succeed
inject "OTP Update" "Please update OTP number to 0572807755 for POS 87654321"

# 3 - Password Reset Arabic - should succeed
inject "تغيير كلمة السر" "السلام عليكم، أريد إعادة تعيين كلمة السر لنقطة البيع 11223344"

# 4 - Unlock French - needs locked account
inject "Débloquer compte" "Merci de débloquer mon compte POS 99887766"

# 5 - Not whitelisted
inject "VPN Access" "Need VPN for POS 33445566"
# Override sender
curl -s -X POST "$API" \
  -H "Content-Type: application/json" \
  -d '{"requester_email":"hacker@gmail.com","subject":"VPN","body":"VPN for POS 33445566"}'
echo ""

# 6 - Missing fields
inject "Need help" "I need help with my POS"

# 7 - Arabic OTP
inject "otp" "رقم الهاتف 0550123456 لـ 55667788"

# 8 - French vague
inject "Erreur système" "J'ai un problème avec mon compte. Aidez-moi svp"

# 9 - Gibberish
inject "asdfgh" "qwerty 12345 abcd !! !! !!"

# 10 - Mixed Darja/French
inject "Demande" "Svp wollah besoin d'aide pour POS 12345 rabi yahafdek"

# 11 - VPN English with full info
inject "VPN Request" "Need VPN access for POS 77777777. Store name: Centre Commercial. Region: Algiers."

# 12 - OTP French
inject "Mise à jour OTP" "Bonjour, veuillez changer mon numéro OTP en 0650123456 pour le POS 74125896"

# 13 - Password Reset French
inject "Réinitialisation mot de passe" "Réinitialiser le mot de passe pour le POS 00000008"

# 14 - Unlock English
inject "Unlock Account" "Please unlock my account for POS 77777777"

# 15 - VPN with bad POS (7 digits)
inject "VPN" "VPN for POS 1234567"

# 16 - OTP with bad OTP (letters)
inject "OTP" "Change OTP to abcdefghi for POS 87654321"

# 17 - Empty subject
inject "" "VPN for POS 11111111"

# 18 - Very long body
inject "Long request" "Bonjour, je suis un utilisateur de Djezzy et j'aimerais obtenir un accès VPN pour mon point de vente. Le code POS est 22222222 et le nom du magasin est Superette Hamza. Je travaille dans la région d'Alger. Merci beaucoup pour votre aide. Cordialement."

# 19 - Reply to feedback (simulated - just test extraction)
inject "RE: Demande VPN" "Le nom du POS est Boutique Alaa"

# 20 - VPN Darja
inject "VPN" "سلام عليكم حاب VPN لل POS 33333333 سميتو محل العربي"

echo ""
echo "=== Done injecting 20 emails ==="
