Name:		nxguard-crs
Version:	4.25.2
Release:	1%{?dist}
Summary:	OWASP Core Rule Set for nxguard
BuildArch:	noarch

License:	Apache-2.0
Source0:	%{name}-%{version}.tar.gz

#Requires:	nxguard-engine>=1.31.8

%description
OWASP Core Rule Set (CRS) for ModSecurity on nxguard.

%prep
cd /root/rpmbuild/BUILD

%build
# No compilation required for rules

%install
install -d %{buildroot}/opt/nxguard/modsec/coreruleset
cp -r /root/rpmbuild/BUILD/coreruleset-%{version}/rules/* %{buildroot}/opt/nxguard/modsec/coreruleset/
#rm -f %{buildroot}/opt/nxguard/modsec/coreruleset/REQUEST-901-INITIALIZATION.conf

%files
%attr(0755, nxguard-admin, nxguard-proxy) /opt/nxguard/modsec/coreruleset

%changelog
* Fri Nov 20 2026 Gustavo Liberatti <gustavo@liberatti.com.br> - 4.25.2-1
- Update OWASP Core Rule Set to LTS version 4.25.2

* Thu Aug 06 2026 Gustavo Liberatti <gustavo@liberatti.com.br> - 4.25.1-1
- Update OWASP Core Rule Set to version 4.25.1

* Wed Feb 11 2026 Gustavo Liberatti <gustavo@liberatti.com.br> - 4.25.1-1
- Split Core Rule Set into its own package
