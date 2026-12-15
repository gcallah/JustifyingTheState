GIT_BRANCH = main
# new files the site build creates (e.g. author photos)
GIT_ADD = docs images
include $(INI_HOME)/common.mk

export ABS_DIR = ./abstracts
export ADDR_DIR = ./addresses
export BIN_DIR = ./bin
export BIO_DIR = ./bios
export CHAP_DIR = ./chapters
export IMG_DIR = ./images
export PDF_DIR = ./chap_pdfs
export KWORD_DIR = ./keywords
export PERM_DIR = ./permissions
export PROP_DIR = ./proposal
# PUB_DIR stages what goes into the archive; SUBMIT_DIR holds what gets
# uploaded: the archive and, separately, the chapter PDFs
export PUB_DIR = ./package
export SUBMIT_DIR = ./submission
export PDF_OUT = $(SUBMIT_DIR)/chapters_pdf
export STRUCT_DIR = ./structure
export TMP_DIR = ./tmp
# Palgrave: archive 'labeled with book title and author name'
export ARCH_NAME = JustifyingTheState-Callahan-Komolafe
export ARCH_DIR = $(SUBMIT_DIR)
export ARCH_FILE = $(ARCH_DIR)/$(ARCH_NAME).zip
export ARCH_PROG = zip
export AUTHOR_FILE = authors.txt
export MISSING_PROG = ./missing.py

FORCE:

# output directory the build writes into:
$(PUB_DIR):
	mkdir -p $@

prod: parts

archive: $(ARCH_FILE)

# exactly what goes into the archive, so a stray file in $(PUB_DIR) can't.
# The chapter PDFs ($(PDF_OUT)) are uploaded separately, not archived.
SUB_FILES = abstracts.docx addresses.docx bios.docx keywords.txt toc.docx \
            chapters_word consent_forms
UPLOADS = $(ARCH_NAME).zip chapters_pdf

$(ARCH_FILE): FORCE
	mkdir -p $(ARCH_DIR)
	rm -f $(ARCH_FILE)
	cd $(PUB_DIR) && $(ARCH_PROG) -r $(CURDIR)/$(ARCH_FILE) $(SUB_FILES) -x "*.DS_Store"
	@for f in $(PUB_DIR)/*; do case " $(SUB_FILES) " in *" $${f##*/} "*) ;; \
	    *) echo "NOT archived (not in SUB_FILES): $$f";; esac; done
	@for f in $(SUBMIT_DIR)/*; do case " $(UPLOADS) " in *" $${f##*/} "*) ;; \
	    *) echo "STRAY file in $(SUBMIT_DIR) (not for upload): $$f";; esac; done

parts: abstracts addresses all_chaps bios keywords permissions toc

keywords: FORCE
	./add_keyword_info.py

$(PUB_DIR)/toc.docx: toc.md | $(PUB_DIR)
	pandoc -o $@ -f markdown -t docx $^

abstracts: $(PUB_DIR)/abstracts.docx

$(PUB_DIR)/abstracts.docx: $(TMP_DIR)/abstracts.md | $(PUB_DIR)
	pandoc -o $@ -f markdown -t docx $^

$(TMP_DIR)/abstracts.md: $(ABS_DIR)/*.md
	cat $^ > $@

addresses: $(PUB_DIR)/addresses.docx

$(PUB_DIR)/addresses.docx: $(TMP_DIR)/addresses.md | $(PUB_DIR)
	pandoc -o $@ -f markdown -t docx $^

$(TMP_DIR)/addresses.md: $(ADDR_DIR)/*.md
	cat $^ > $@

bios: $(PUB_DIR)/bios.docx

$(PUB_DIR)/bios.docx: $(TMP_DIR)/bios.md | $(PUB_DIR)
	pandoc -o $@ -f markdown -t docx $^

$(TMP_DIR)/bios.md: $(BIO_DIR)/*.md
	cat $^ > $@

# Chapters go into $(PUB_DIR)/chapters_word as '<Author><nn>.docx' (Garrard06), with a
# PDF of each in $(PDF_OUT); consent forms go in their own
# folder (Palgrave Manuscript Guidelines).  See package_chaps.py.
all_chaps: FORCE
	BOOK_NAME=$(ARCH_NAME) ./package_chaps.py

permissions: FORCE
	./package_chaps.py --consent

# The whole book as one PDF ($(BOOK_PDF)), chapters in order.txt order with a
# bookmark for each -- for reading and review; Palgrave wants only the
# individual chapter PDFs, so it stays out of the submission.
export BOOK_PDF = ./$(ARCH_NAME).pdf

book_pdf: FORCE
	BOOK_NAME=$(ARCH_NAME) ./package_chaps.py --book

toc: $(PUB_DIR)/toc.docx

# Targets to check for missing files:
whats_missing: missing_abs missing_addrs missing_bios missing_chaps missing_keywords missing_perms

missing_abs: FORCE
	$(MISSING_PROG) $(AUTHOR_FILE) $(ABS_DIR)
	
missing_addrs: FORCE
	$(MISSING_PROG) $(AUTHOR_FILE) $(ADDR_DIR)
	
missing_bios: FORCE
	$(MISSING_PROG) $(AUTHOR_FILE) $(BIO_DIR)

missing_chaps: FORCE
	$(MISSING_PROG) $(AUTHOR_FILE) $(CHAP_DIR) docx

missing_keywords: FORCE
	$(MISSING_PROG) $(AUTHOR_FILE) $(KWORD_DIR)

missing_perms: FORCE
	$(MISSING_PROG) $(AUTHOR_FILE) $(PERM_DIR) pdf

# Author photos are optional, so this isn't part of whats_missing:
missing_images: FORCE
	$(MISSING_PROG) $(AUTHOR_FILE) $(IMG_DIR) jpg

# Proposal related targets
prop_parts: abstracts bios toc proposal

proposal: $(PROP_DIR)/prop.docx $(PROP_DIR)/palgrave.docx

$(PROP_DIR)/prop.docx: $(PROP_DIR)/prop.md
	pandoc -o $@ -f markdown -t docx $^

$(PROP_DIR)/palgrave.docx: $(PROP_DIR)/palgrave.md
	pandoc -o $@ -f markdown -t docx $^

# GitHub Pages site (TOC, abstracts and bios only) is built into docs/:
site: FORCE
	./bin/site.py

# rebuild the site, then commit and push it (common.mk's `github`)
# so GitHub Pages serves it:
publish: site
	$(MAKE) github
