Name:           ssdeep
Version:        2.14.1
Release:        1%{?dist}
Summary:        Fuzzy hashing API and fuzzy hashing tool

License:        GPL-2.0
BuildRequires:  gcc gcc-c++ make automake libtool zlib-devel openssl-devel

%global debug_package %{nil}

%description
ssdeep is a fuzzy hashing API and tool.

%build
cd %{_builddir}/ssdeep-release-%{version}
./bootstrap
./configure --prefix=/usr --libdir=%{_libdir}
make %{?_smp_mflags}

%install
rm -rf %{buildroot}
cd ssdeep-release-%{version}

make install DESTDIR=%{buildroot}
rm -f %{buildroot}/usr/lib*/*.la

%files
/usr/bin/ssdeep
/usr/lib*/libfuzzy.so*
/usr/lib*/libfuzzy.a
/usr/include/fuzzy.h
/usr/include/edit_dist.h
/usr/share/man/man1/ssdeep.1*

%post
/sbin/ldconfig

%changelog
* Thu Aug 06 2026 Gustavo Liberatti <gustavo@liberatti.com.br> - 2.14.1-1
- Standardize RPM spec metadata and build configuration

* Sat Aug 19 2023 Gustavo Liberatti <gustavo@liberatti.com.br> - 2.14.1-1
- Initial ssdeep RPM spec creation