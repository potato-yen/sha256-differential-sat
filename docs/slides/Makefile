# Build the Part 4-5 slides: make (needs XeLaTeX, latexmk and Google Chrome).
FIGDIR := ../report-figures
FIGS   := 05-formal-results
PDFS   := $(FIGS:%=build/figures/%.pdf)

all: build/part4-5.pdf

build/figures/%.pdf: $(FIGDIR)/%.svg svg2pdf.sh
	./svg2pdf.sh $< $@

build/part4-5.pdf: part4-5.tex beamerthemereport.sty $(PDFS)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build part4-5.tex

clean:
	rm -rf build

.PHONY: all clean
