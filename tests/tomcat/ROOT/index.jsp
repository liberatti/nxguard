<%@ page contentType="application/json; charset=UTF-8" session="true" import="java.security.cert.X509Certificate" %><%!
  private static String jsonStr(Object value) {
    if (value == null) {
      return "null";
    }
    String s = String.valueOf(value);
    StringBuilder sb = new StringBuilder(s.length() + 2);
    sb.append('"');
    for (int i = 0; i < s.length(); i++) {
      char c = s.charAt(i);
      switch (c) {
        case '"':  sb.append("\\\""); break;
        case '\\': sb.append("\\\\"); break;
        case '\b': sb.append("\\b");  break;
        case '\f': sb.append("\\f");  break;
        case '\n': sb.append("\\n");  break;
        case '\r': sb.append("\\r");  break;
        case '\t': sb.append("\\t");  break;
        default:
          if (c < 0x20) {
            sb.append(String.format("\\u%04x", (int) c));
          } else {
            sb.append(c);
          }
      }
    }
    sb.append('"');
    return sb.toString();
  }
%><%
  Object certsObj = request.getAttribute("javax.servlet.request.X509Certificate");
  X509Certificate[] certs = (certsObj instanceof X509Certificate[]) ? (X509Certificate[]) certsObj : null;
  boolean hasClientCert = (certs != null && certs.length > 0);
  String clientCertSubject = hasClientCert ? certs[0].getSubjectX500Principal().getName() : null;
  Object sslCipher = request.getAttribute("javax.servlet.request.cipher_suite");
  Object sslKeySize = request.getAttribute("javax.servlet.request.key_size");
  response.setHeader("X-AJP-Test", "ok");
%>{
  "method": <%= jsonStr(request.getMethod()) %>,
  "uri": <%= jsonStr(request.getRequestURI()) %>,
  "query": <%= jsonStr(request.getQueryString()) %>,
  "protocol": <%= jsonStr(request.getProtocol()) %>,
  "scheme": <%= jsonStr(request.getScheme()) %>,
  "secure": <%= request.isSecure() %>,
  "remote_addr": <%= jsonStr(request.getRemoteAddr()) %>,
  "remote_port": <%= request.getRemotePort() %>,
  "server_name": <%= jsonStr(request.getServerName()) %>,
  "server_port": <%= request.getServerPort() %>,
  "session_id": <%= jsonStr(session.getId()) %>,
  "ssl_cipher": <%= jsonStr(sslCipher) %>,
  "ssl_key_size": <%= (sslKeySize instanceof Number) ? sslKeySize : "null" %>,
  "has_client_cert": <%= hasClientCert %>,
  "client_cert_subject": <%= jsonStr(clientCertSubject) %>
}
