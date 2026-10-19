def shellSingleQuote(String value) {
    // GEO-002 local security patch: external metadata must remain one literal
    // shell argument even when it contains quotes or shell metacharacters.
    return "'" + value.replace("'", "'\\''") + "'"
}

process SRA_FASTQ_FTP {
    tag "${meta.id}"
    label 'process_low'
    label 'error_retry'

    conda "${moduleDir}/environment.yml"
    container "${workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container
        ? 'https://community-cr-prod.seqera.io/docker/registry/v2/blobs/sha256/29/2938c24ccc7875ffddf253ead323193a509f0061884a05f43224bb25d9d85b12/data'
        : 'community.wave.seqera.io/library/gzip_wget:041a8ba200c3fa3f'}"

    input:
    tuple val(meta), val(fastq)

    output:
    tuple val(meta), path("*fastq.gz"), emit: fastq
    tuple val(meta), path("*md5"), emit: md5
    tuple val("${task.process}"), val('wget'), eval('wget --version | head -n 1 | sed  "s/^GNU Wget //; s/ .*\$//"'), emit: versions_wget, topic: versions

    script:
    def args = task.ext.args ?: ''
    def id = shellSingleQuote(meta.id.toString())
    def md5_1 = shellSingleQuote(meta.md5_1.toString())
    def url_1 = shellSingleQuote(fastq[0].toString())
    if (meta.single_end) {
        """
        set -euo pipefail

        validate_ena_url() {
            local url="\$1"
            local mate_suffix="\$2"
            local pattern='^https://ftp\\.sra\\.ebi\\.ac\\.uk/vol1/[A-Za-z0-9._~%+@,/-]+\\.fastq\\.gz'
            [[ "\$url" =~ \$pattern && "\$url" == *.fastq.gz ]] || { echo "SOP-GEO-002: unsafe ENA FASTQ URL" >&2; exit 1; }
            local path="\${url#https://ftp.sra.ebi.ac.uk}"
            [[ "\$path" == *"//"* || "\$path" == *"/../"* || "\$path" == *"/./"* ]] && {
                echo "SOP-GEO-002: unsafe ENA FASTQ path" >&2
                exit 1
            }
            if [[ -n "\$mate_suffix" && "\$url" != *"\${mate_suffix}.fastq.gz" ]]; then
                echo "SOP-GEO-002: inconsistent ENA paired mate naming" >&2
                exit 1
            fi
        }

        id_value=${id}
        md5_1_value=${md5_1}
        url_1_value=${url_1}
        [[ "\$id_value" =~ ^[SED]RX[0-9]+_[SED]RR[0-9]+\$ ]] || {
            echo "SOP-GEO-002: unsafe ENA run identifier" >&2
            exit 1
        }
        [[ "\$md5_1_value" =~ ^[0-9a-fA-F]{32}\$ ]] || {
            echo "SOP-GEO-002: unsafe ENA MD5" >&2
            exit 1
        }
        validate_ena_url "\$url_1_value" ""

        wget \\
            ${args} \\
            -O "\$id_value.fastq.gz" \\
            -- "\$url_1_value"

        printf '%s  %s\\n' "\$md5_1_value" "\$id_value.fastq.gz" > "\$id_value.fastq.gz.md5"
        md5sum -c "\$id_value.fastq.gz.md5"
        """
    }
    else {
        def md5_2 = shellSingleQuote(meta.md5_2.toString())
        def url_2 = shellSingleQuote(fastq[1].toString())
        """
        set -euo pipefail

        validate_ena_url() {
            local url="\$1"
            local mate_suffix="\$2"
            local pattern='^https://ftp\\.sra\\.ebi\\.ac\\.uk/vol1/[A-Za-z0-9._~%+@,/-]+\\.fastq\\.gz'
            [[ "\$url" =~ \$pattern && "\$url" == *.fastq.gz ]] || { echo "SOP-GEO-002: unsafe ENA FASTQ URL" >&2; exit 1; }
            local path="\${url#https://ftp.sra.ebi.ac.uk}"
            [[ "\$path" == *"//"* || "\$path" == *"/../"* || "\$path" == *"/./"* ]] && {
                echo "SOP-GEO-002: unsafe ENA FASTQ path" >&2
                exit 1
            }
            if [[ -n "\$mate_suffix" && "\$url" != *"\${mate_suffix}.fastq.gz" ]]; then
                echo "SOP-GEO-002: inconsistent ENA paired mate naming" >&2
                exit 1
            fi
        }

        id_value=${id}
        md5_1_value=${md5_1}
        md5_2_value=${md5_2}
        url_1_value=${url_1}
        url_2_value=${url_2}
        [[ "\$id_value" =~ ^[SED]RX[0-9]+_[SED]RR[0-9]+\$ ]] || {
            echo "SOP-GEO-002: unsafe ENA run identifier" >&2
            exit 1
        }
        [[ "\$md5_1_value" =~ ^[0-9a-fA-F]{32}\$ ]] || {
            echo "SOP-GEO-002: unsafe ENA MD5" >&2
            exit 1
        }
        [[ "\$md5_2_value" =~ ^[0-9a-fA-F]{32}\$ ]] || {
            echo "SOP-GEO-002: unsafe ENA MD5" >&2
            exit 1
        }
        validate_ena_url "\$url_1_value" "_1"
        validate_ena_url "\$url_2_value" "_2"

        wget \\
            ${args} \\
            -O "\${id_value}_1.fastq.gz" \\
            -- "\$url_1_value"

        printf '%s  %s\\n' "\$md5_1_value" "\${id_value}_1.fastq.gz" > "\${id_value}_1.fastq.gz.md5"
        md5sum -c "\${id_value}_1.fastq.gz.md5"

        wget \\
            ${args} \\
            -O "\${id_value}_2.fastq.gz" \\
            -- "\$url_2_value"

        printf '%s  %s\\n' "\$md5_2_value" "\${id_value}_2.fastq.gz" > "\${id_value}_2.fastq.gz.md5"
        md5sum -c "\${id_value}_2.fastq.gz.md5"
        """
    }

    stub:
    if (meta.single_end) {
        """
        echo | gzip > ${meta.id}.fastq.gz
        touch ${meta.id}.fastq.gz.md5
        """
    }
    else {
        """
        echo | gzip > ${meta.id}_1.fastq.gz
        echo | gzip > ${meta.id}_2.fastq.gz
        touch ${meta.id}_1.fastq.gz.md5
        touch ${meta.id}_2.fastq.gz.md5
        """
    }
}
