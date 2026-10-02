workflow CHANNEL_SRA_CREATE_CSV {
    take:
    ch_sra_metadata // channel: [ meta ]
    pipeline // val: pipeline name
    strandedness // val: strandedness
    mapping_fields // val: mapping fields
    outdir // val: output directory

    main:
    // Create samplesheet CSV from metadata
    ch_samplesheet = ch_sra_metadata
        .map { meta ->
            def pipeline_map = buildPipelineMap(meta, pipeline, strandedness)
            // Deposited titles may contain quotes and commas. Escape every CSV
            // value before SOP GEO-002 reconciles this sheet with approved facts.
            def csv_cell = { value -> '"' + "${value}".replace('"', '""') + '"' }
            def header = pipeline_map.keySet().collect(csv_cell).join(",")
            def values = pipeline_map.values().collect(csv_cell).join(",")
            return "${header}\n${values}"
        }
        .collectFile(name: 'tmp_samplesheet.csv', newLine: true, keepHeader: true, sort: true)
        .map { file -> file.text.tokenize('\n').join('\n') }
        .collectFile(name: 'samplesheet.csv', storeDir: "${outdir}/samplesheet")

    // Create mappings CSV from selected fields
    ch_mappings = ch_sra_metadata
        .map { meta ->
            def pipeline_map = buildPipelineMap(meta, pipeline, strandedness)

            def fields = mapping_fields ? ['sample'] + mapping_fields.split(',').collect { field -> field.trim().toLowerCase() } : []
            if ((pipeline_map.keySet() + fields).unique().size() != pipeline_map.keySet().size()) {
                error("Invalid option for '--sample_mapping_fields': ${mapping_fields}.\nValid options: ${pipeline_map.keySet().join(', ')}")
            }

            def csv_cell = { value -> '"' + "${value}".replace('"', '""') + '"' }
            def header = fields.collect(csv_cell).join(",")
            def values = fields.collect { field -> csv_cell(pipeline_map[field]) }.join(",")
            return "${header}\n${values}"
        }
        .collectFile(name: 'tmp_id_mappings.csv', newLine: true, keepHeader: true, sort: true)
        .map { file -> file.text.tokenize('\n').join('\n') }
        .collectFile(name: 'id_mappings.csv', storeDir: "${outdir}/samplesheet")

    emit:
    samplesheet = ch_samplesheet
    mappings    = ch_mappings
}

// FUNCTIONS

def buildPipelineMap(meta, pipeline, strandedness) {
    def pipeline_extras = [
        ampliseq: [run: ''],
        atacseq: [replicate: 1],
        mag: [group: '', short_reads_platform: 'ILLUMINA', long_reads_platform: ''],
        rnaseq: [strandedness: strandedness],
        sarek: [patient: meta.sample_accession],
        taxprofiler: [fasta: ''],
    ]

    return [
        sample: "${meta.id.toString().split('_')[0..-2].join('_')}",
        fastq_1: meta.fastq_1,
        fastq_2: meta.fastq_2,
    ] + (pipeline_extras[pipeline] ?: [:]) + meta.subMap(meta.keySet() - ['id', 'md5_1', 'md5_2', 'single_end', 'fastq_1', 'fastq_2'])
}
