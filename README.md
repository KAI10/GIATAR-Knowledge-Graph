# GIATAR Knowledge Graph

A Neo4j knowledge graph implementation of the Global Invasive and Alien Traits and Records (GIATAR) dataset, enabling advanced graph-based queries and analysis for invasion ecology research.

## Table of Contents

- [About GIATAR Dataset](#about-giatar-dataset)
- [Why a Knowledge Graph?](#why-a-knowledge-graph)
- [Schema Overview](#schema-overview)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Building the Knowledge Graph](#building-the-knowledge-graph)
- [Example Queries](#example-queries)
- [Performance Considerations](#performance-considerations)
- [Citation](#citation)
- [License](#license)

---

## About GIATAR Dataset

The Global Invasive and Alien Traits and Records (GIATAR) dataset is a comprehensive, standardized database of invasive and alien species compiled from multiple authoritative sources:

- **Coverage**: 46,666 alien taxa across 249 countries
- **Records**: 827,300 dated first occurrence records at country scale
- **Traits**: Biological characteristics including hosts, pathways, climate preferences, and habitats
- **Sources**: Integrates data from GBIF, CABI, EPPO, DAISIE, and SInAS

**Original Publication**: Saffer, A., Worm, T., Takeuchi, Y. et al. (2024). *GIATAR: a Spatio-temporal Dataset of Global Invasive and Alien Species and their Traits*. Scientific Data 11, 991. [https://doi.org/10.1038/s41597-024-03824-w](https://doi.org/10.1038/s41597-024-03824-w)

**Dataset Repository**: [https://zenodo.org/records/17123201](https://zenodo.org/records/17123201)

---

## Why a Knowledge Graph?

While the original GIATAR dataset provides Python and R query functions for tabular data access, a knowledge graph representation offers several advantages:

### Enhanced Analytical Capabilities

1. **Multi-hop Relationship Queries**: Traverse complex relationships across species, hosts, pathways, and countries in a single query
2. **Network Analysis**: Apply graph algorithms to identify invasion hubs, super-spreader species, and critical pathways
3. **Pattern Detection**: Discover temporal invasion waves, co-occurrence patterns, and ecological similarities
4. **Intuitive Queries**: Express complex ecological relationships naturally using graph patterns

### Practical Applications

- **Risk Assessment**: Multi-factor invasion risk calculations combining trade, hosts, and climate
- **Early Warning Systems**: Identify potential invasion routes before species reach target countries
- **Policy Support**: Pathway effectiveness analysis for biosecurity resource allocation
- **Research**: Enable comparative invasion ecology studies across taxa and regions

### Preserved Functionality

The knowledge graph maintains compatibility with the original authors' query functions while adding graph-specific capabilities.

---

## Schema Overview

### Node Types

| Node Label | Description | Count | Primary Key |
|------------|-------------|-------|-------------|
| `Species` | Invasive/alien taxa with taxonomic hierarchy | 46,666 | `usageKey` |
| `Country` | Countries and territories | 249 | `iso3` |
| `Host` | Host organisms (plants, animals) | 1,000+ | `name` |
| `Pathway` | Introduction pathways | 50+ | `name` |
| `Vector` | Transport vectors | 100+ | `name` |
| `Environment` | Habitats and ecosystems | 200+ | `name` |
| `Climate` | Climate classifications | 100+ | `koppenCode` |
| `BiogeographicRegion` | Major biogeographic regions | 7 | `name` |
| `CommonName` | Vernacular names (multi-language) | 200,000+ | `id` |

### Relationship Types

| Relationship | Description | Properties | Count |
|--------------|-------------|------------|-------|
| `FIRST_RECORDED_IN` | Species → Country | `year`, `source`, `native` | 827,000+ |
| `NATIVE_TO` | Species → Country | `source`, `bioregion` | Variable |
| `FEEDS_ON` | Species → Host | `context`, `specificity` | 25,000+ |
| `USES_PATHWAY` | Species → Pathway | `notes`, `longDistance` | 30,000+ |
| `VECTORED_BY` | Species → Vector | `notes`, `local` | Variable |
| `INHABITS` | Species → Environment | `presence`, `status` | 20,000+ |
| `PREFERS_CLIMATE` | Species → Climate | `status`, `description` | Variable |
| `BELONGS_TO` | Country → BiogeographicRegion | - | Variable |
| `KNOWN_AS` | Species → CommonName | `language`, `isPreferred` | 200,000+ |

### Schema Diagram

```
(Species)-[:FIRST_RECORDED_IN]->(Country)-[:BELONGS_TO]->(BiogeographicRegion)
(Species)-[:NATIVE_TO]->(Country)
(Species)-[:FEEDS_ON]->(Host)
(Species)-[:USES_PATHWAY]->(Pathway)
(Species)-[:VECTORED_BY]->(Vector)
(Species)-[:INHABITS]->(Environment)
(Species)-[:PREFERS_CLIMATE]->(Climate)
(Species)-[:KNOWN_AS]->(CommonName)
```

---

## Prerequisites

### Software Requirements

- **Python 3.8+**
- **Neo4j 5.x** (Desktop or Server)
  - Download: [https://neo4j.com/download/](https://neo4j.com/download/)
- **GIATAR Dataset** (downloaded and extracted)

### Python Dependencies

```bash
pip install pandas numpy neo4j pathlib
```

### Neo4j Configuration

For optimal performance with large datasets, adjust Neo4j memory settings in `neo4j.conf`:

```
dbms.memory.heap.initial_size=2G
dbms.memory.heap.max_size=4G
dbms.memory.transaction.total.max=2G
```

---

## Installation

### 1. Clone Repository

```bash
git clone https://github.com/KAI10/GIATAR-Knowledge-Graph.git
cd GIATAR-Knowledge-Graph
```

### 2. Download GIATAR Dataset

Download from Zenodo:
```bash
# Option 1: Manual download
# Visit https://zenodo.org/records/17123201
# Download GIATAR.zip and extract to ./GIATAR_data/

# Option 2: Command line (Linux/Mac)
wget https://zenodo.org/records/17123201/files/GIATAR.zip
unzip GIATAR.zip -d GIATAR_data/
```

Expected directory structure:
```
GIATAR_data/
├── occurrences/
│   ├── first_records.csv
│   └── all_records.csv
├── GBIF data/
│   └── GBIF_backbone_invasive.csv
├── EPPO data/
│   ├── EPPO_hosts.csv
│   ├── EPPO_names.csv
│   └── EPPO_categorization.csv
├── CABI data/
│   └── CABI_tables/
│       ├── tohostPlants.csv
│       ├── topathwayCauses.csv
│       └── ... (18 more files)
├── DAISIE data/
│   ├── DAISIE_pathways.csv
│   ├── DAISIE_habitat.csv
│   └── ... (4 more files)
└── Link files (*.csv)
```

### 3. Setup Neo4j

**Neo4j Desktop:**
1. Create a new database
2. Set password (default: `password`)
3. Start the database

**Neo4j Docker:**
```bash
docker run \
    --name giatar-neo4j \
    -p7474:7474 -p7687:7687 \
    -d \
    -v $HOME/neo4j/data:/data \
    --env NEO4J_AUTH=neo4j/password \
    neo4j:5.15
```

---

## Building the Knowledge Graph

### Step 1: Configure Connection

Edit `giatar_kg.py`:

```python
# Configuration
NEO4J_URI = "bolt://localhost:7687"
NEO4J_USERNAME = "neo4j"
NEO4J_PASSWORD = "your_password_here"  # Change this
GIATAR_DATA_PATH = "./GIATAR_data"
```

### Step 2: Run Builder Script

```bash
python giatar_kg.py
```

The script will:
1. Connect to Neo4j
2. Create schema (constraints and indexes)
3. Load data from GIATAR CSV files
4. Create nodes (Species, Countries, Hosts, etc.)
5. Create relationships
6. Display statistics

**Expected Runtime**: 10-30 minutes depending on system

**Expected Output**:
```
🌍 GIATAR Knowledge Graph Builder
==================================================
Clear existing database? (y/n): n
Setting up Neo4j schema...
✓ Schema setup complete

Loading GIATAR data from: ./GIATAR_data
✓ Loaded SINAS_link.csv: 39,472 rows
✓ Loaded first_records.csv: 898,007 rows
...

Building knowledge graph...
✓ Created 46,666 Species nodes
✓ Created 249 Country nodes
✓ Created 827,300 invasion relationships
...

🎉 GIATAR Knowledge Graph Statistics
==================================================
Total Nodes: 48,150
Total Relationships: 842,300

Node Types:
  Species             : 46,666
  Country             : 249
  Host                : 1,200
  ...
```

### Step 3: Verify Installation

Open Neo4j Browser: [http://localhost:7474](http://localhost:7474)

Run verification query:
```cypher
MATCH (n) RETURN labels(n), COUNT(n) ORDER BY COUNT(n) DESC
```

---

## Example Queries

### Basic Queries (Replicate Authors' Functions)

#### 1. Get First Introductions for a Species

```cypher
// Equivalent to: get_first_introductions("Tuta absoluta")
MATCH (s:Species)-[r:FIRST_RECORDED_IN]->(c:Country)
WHERE s.canonicalName CONTAINS "Tuta absoluta"
RETURN s.canonicalName as Species,
       c.iso3 as CountryCode,
       c.name as Country,
       r.year as Year,
       r.source as Source
ORDER BY r.year
LIMIT 20
```

#### 2. Get Hosts and Pathways

```cypher
// Equivalent to: get_hosts_and_vectors("Tuta absoluta")
MATCH (s:Species)
WHERE s.canonicalName CONTAINS "Tuta absoluta"

OPTIONAL MATCH (s)-[:FEEDS_ON]->(h:Host)
OPTIONAL MATCH (s)-[:USES_PATHWAY]->(p:Pathway)

RETURN s.canonicalName as Species,
       COLLECT(DISTINCT h.name) as Hosts,
       COLLECT(DISTINCT p.name) as Pathways
```

#### 3. Filter Species by Taxonomy

```cypher
// Equivalent to: get_species_list(phylum="Arthropoda")
MATCH (s:Species {phylum: "Arthropoda"})
RETURN s.canonicalName as Species,
       s.class as Class,
       s.order as Order,
       s.family as Family
ORDER BY s.canonicalName
LIMIT 50
```

#### 4. Find Species by Host

```cypher
// Equivalent to: get_taxa_by_host("tomato")
MATCH (h:Host)<-[:FEEDS_ON]-(s:Species)
WHERE h.name CONTAINS "Solanum lycopersicum" OR h.name CONTAINS "tomato"
RETURN DISTINCT s.canonicalName as Species,
       s.phylum as Phylum,
       h.name as Host
ORDER BY Species
LIMIT 20
```

---

### Advanced Graph Queries

#### 5. Rapid Invasion Timeline Analysis

Find species that rapidly invaded multiple countries:

```cypher
MATCH (s:Species)-[r:FIRST_RECORDED_IN]->(c:Country)
WHERE r.year IS NOT NULL AND r.year >= 1990

WITH s, 
     COUNT(c) as country_count,
     MIN(r.year) as first_invasion,
     MAX(r.year) as last_invasion

WHERE country_count >= 5

WITH s, country_count, first_invasion, last_invasion,
     (last_invasion - first_invasion) as invasion_span

WHERE invasion_span <= 10 AND invasion_span > 0

RETURN 
    s.canonicalName as Species,
    s.phylum as Phylum,
    country_count as CountriesInvaded,
    first_invasion as FirstYear,
    last_invasion as LastYear,
    invasion_span as YearsToSpread,
    ROUND(country_count * 1.0 / invasion_span, 2) as InvasionRate

ORDER BY InvasionRate DESC
LIMIT 15
```

**Use Case**: Identify high-risk species with rapid invasion potential for early warning systems.

---

#### 6. Pathway Effectiveness Ranking

Analyze which pathways are most effective:

```cypher
MATCH (p:Pathway)<-[:USES_PATHWAY]-(s:Species)-[:FIRST_RECORDED_IN]->(c:Country)

WITH p,
     COUNT(DISTINCT s) as species_count,
     COUNT(DISTINCT c) as countries_invaded,
     COUNT(*) as total_invasions

WHERE species_count >= 5

RETURN 
    p.name as Pathway,
    p.category as Category,
    species_count as SpeciesUsing,
    countries_invaded as CountriesReached,
    total_invasions as TotalInvasions,
    ROUND(total_invasions * 1.0 / species_count, 2) as AvgInvasionsPerSpecies

ORDER BY total_invasions DESC
LIMIT 20
```

**Use Case**: Prioritize biosecurity resources on high-risk pathways.

---

#### 7. Regional Invasion Hotspots

Identify countries with highest invasion diversity:

```cypher
MATCH (c:Country)<-[:FIRST_RECORDED_IN]-(s:Species)
MATCH (c)-[:BELONGS_TO]->(r:BiogeographicRegion)

WITH c, r,
     COUNT(DISTINCT s) as species_count,
     COLLECT(DISTINCT s.phylum) as phyla

WHERE species_count >= 100

RETURN 
    c.name as Country,
    c.continent as Continent,
    r.name as BiogeographicRegion,
    species_count as InvasiveSpecies,
    SIZE(phyla) as TaxonomicDiversity,
    phyla

ORDER BY species_count DESC
LIMIT 20
```

**Use Case**: Identify geographic hotspots requiring enhanced biosecurity.

---

#### 8. Multi-Pathway Species Detection

Find adaptable species using diverse pathways:

```cypher
MATCH (s:Species)-[:USES_PATHWAY]->(p:Pathway)

WITH s, COLLECT(DISTINCT p.name) as pathways
WHERE SIZE(pathways) >= 3

MATCH (s)-[:FIRST_RECORDED_IN]->(c:Country)

RETURN 
    s.canonicalName as Species,
    s.phylum as Phylum,
    SIZE(pathways) as PathwayCount,
    pathways as PathwaysUsed,
    COUNT(DISTINCT c) as CountriesInvaded,
    SIZE(pathways) * COUNT(DISTINCT c) as RiskScore

ORDER BY RiskScore DESC
LIMIT 15
```

**Use Case**: Identify highly adaptable species with diverse invasion strategies.

---

#### 9. Taxonomic Invasion Patterns

Analyze invasion trends by taxonomic group:

```cypher
MATCH (s:Species)-[r:FIRST_RECORDED_IN]->(c:Country)
WHERE s.phylum IS NOT NULL 
  AND r.year >= 2000

WITH s.phylum as Phylum,
     COUNT(DISTINCT s) as species_count,
     COUNT(DISTINCT c) as countries_invaded,
     AVG(r.year) as avg_year,
     COLLECT(DISTINCT c.continent) as continents

RETURN 
    Phylum,
    species_count as SpeciesCount,
    countries_invaded as CountriesInvaded,
    ROUND(avg_year) as AvgInvasionYear,
    SIZE(continents) as ContinentsReached,
    continents

ORDER BY species_count DESC
LIMIT 10
```

**Use Case**: Understand which taxonomic groups pose greatest threats globally.

---

## Performance Considerations

### Query Optimization

1. **Use LIMIT**: Always limit results during exploration
2. **Filter Early**: Apply WHERE clauses before aggregations
3. **Use Indexes**: Queries on `usageKey`, `canonicalName`, `iso3`, `year` are indexed
4. **Avoid Cartesian Products**: Connect MATCH patterns with relationships

### Memory Management

For complex queries, you may need to increase Neo4j memory:

```
# neo4j.conf
dbms.memory.transaction.total.max=4G
```

### Common Issues

**Out of Memory**: Reduce query scope or increase memory allocation  
**Slow Queries**: Add indexes or refactor to use relationship patterns  
**Connection Timeout**: Check Neo4j is running and credentials are correct

---

## Citation

If you use this knowledge graph implementation in your research, please cite both the original GIATAR dataset and this repository:

**GIATAR Dataset**:
```bibtex
@article{saffer2024giatar,
  title={GIATAR: a Spatio-temporal Dataset of Global Invasive and Alien Species and their Traits},
  author={Saffer, Ariel and Worm, Thom and Takeuchi, Yu and Meentemeyer, Ross},
  journal={Scientific Data},
  volume={11},
  number={1},
  pages={991},
  year={2024},
  publisher={Nature Publishing Group},
  doi={10.1038/s41597-024-03824-w}
}
```

**Knowledge Graph Implementation**:
```bibtex
@software{giatar_kg_2025,
  title={GIATAR Knowledge Graph: Neo4j Implementation},
  author={Kazi Ashik Islam},
  year={2025},
  url={https://github.com/KAI10/GIATAR-knowledge-graph}
}
```

---

## License

This knowledge graph implementation is released under the MIT License. The original GIATAR dataset is licensed under CC BY-NC-ND 4.0.

**GIATAR Dataset License**: Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International  
**Implementation License**: MIT License

---

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

Areas for contribution:
- Additional query examples
- Performance optimizations
- Integration with other biodiversity databases
- Visualization tools
- Documentation improvements

---

## Acknowledgments

- Original GIATAR dataset authors: Ariel Saffer, Thom Worm, Yu Takeuchi, Ross Meentemeyer
- Data sources: GBIF, CABI, EPPO, DAISIE, SInAS
- Neo4j community for graph database technology

---

## Contact

For questions or issues:
- Open an issue on GitHub
- Contact: ikaziashik@virginia.edu
- Original GIATAR dataset: [https://zenodo.org/records/17123201](https://zenodo.org/records/17123201)

---

## Additional Resources

- [Neo4j Documentation](https://neo4j.com/docs/)
- [Cypher Query Language](https://neo4j.com/docs/cypher-manual/current/)
- [GIATAR Research Paper](https://doi.org/10.1038/s41597-024-03824-w)
- [Graph Data Science](https://neo4j.com/docs/graph-data-science/current/)