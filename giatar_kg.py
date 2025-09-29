"""
Complete GIATAR Knowledge Graph Builder
Creates a comprehensive Neo4j knowledge graph from GIATAR dataset
"""

import pandas as pd
import numpy as np
from neo4j import GraphDatabase
import logging
from pathlib import Path
from typing import Dict, List, Optional
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GIATARKnowledgeGraphBuilder:
    """Complete GIATAR Knowledge Graph builder supporting all queries"""
    
    def __init__(self, uri, username, password):
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self.data_path = None
        self.stats = {}
        logger.info(f"Connected to Neo4j at {uri}")
    
    def close(self):
        if self.driver:
            self.driver.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    def setup_schema(self):
        """Create Neo4j schema constraints and indexes"""
        logger.info("Setting up Neo4j schema...")
        
        schema_queries = [
            # Node constraints
            "CREATE CONSTRAINT species_usage_key IF NOT EXISTS FOR (s:Species) REQUIRE s.usageKey IS UNIQUE",
            "CREATE CONSTRAINT country_iso3 IF NOT EXISTS FOR (c:Country) REQUIRE c.iso3 IS UNIQUE",
            "CREATE CONSTRAINT host_name IF NOT EXISTS FOR (h:Host) REQUIRE h.name IS UNIQUE",
            "CREATE CONSTRAINT pathway_name IF NOT EXISTS FOR (p:Pathway) REQUIRE p.name IS UNIQUE", 
            "CREATE CONSTRAINT vector_name IF NOT EXISTS FOR (v:Vector) REQUIRE v.name IS UNIQUE",
            "CREATE CONSTRAINT environment_name IF NOT EXISTS FOR (e:Environment) REQUIRE e.name IS UNIQUE",
            "CREATE CONSTRAINT climate_code IF NOT EXISTS FOR (cl:Climate) REQUIRE cl.koppenCode IS UNIQUE",
            "CREATE CONSTRAINT region_name IF NOT EXISTS FOR (r:BiogeographicRegion) REQUIRE r.name IS UNIQUE",
            "CREATE CONSTRAINT common_name_id IF NOT EXISTS FOR (cn:CommonName) REQUIRE cn.id IS UNIQUE",
            
            # Performance indexes
            "CREATE INDEX species_canonical_name IF NOT EXISTS FOR (s:Species) ON (s.canonicalName)",
            "CREATE INDEX species_scientific_name IF NOT EXISTS FOR (s:Species) ON (s.scientificName)",
            "CREATE INDEX species_phylum IF NOT EXISTS FOR (s:Species) ON (s.phylum)",
            "CREATE INDEX species_class IF NOT EXISTS FOR (s:Species) ON (s.class)",
            "CREATE INDEX species_family IF NOT EXISTS FOR (s:Species) ON (s.family)",
            "CREATE INDEX country_name IF NOT EXISTS FOR (c:Country) ON (c.name)",
            "CREATE INDEX invasion_year IF NOT EXISTS FOR ()-[r:FIRST_RECORDED_IN]-() ON (r.year)",
            "CREATE INDEX invasion_source IF NOT EXISTS FOR ()-[r:FIRST_RECORDED_IN]-() ON (r.source)"
        ]
        
        with self.driver.session() as session:
            for query in schema_queries:
                try:
                    session.run(query)
                except Exception as e:
                    logger.warning(f"Schema query may already exist: {e}")
        
        logger.info("Schema setup complete")
    
    def clear_database(self):
        """Clear existing data"""
        logger.warning("Clearing database...")
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        logger.info("Database cleared")
    
    def load_data(self, data_path: str):
        """Load GIATAR dataset from directory structure"""
        self.data_path = Path(data_path)
        logger.info(f"Loading GIATAR data from: {self.data_path}")
        
        if not self.data_path.exists():
            raise FileNotFoundError(f"Data path not found: {self.data_path}")
        
        # Load data by group following appendix structure
        self._load_link_files()
        self._load_occurrence_files()
        self._load_gbif_data()
        self._load_eppo_data()
        self._load_cabi_data()
        self._load_daisie_data()
        
        logger.info("Data loading complete")
    
    def _load_link_files(self):
        """Load link files that map species between sources"""
        logger.info("Loading link files...")
        self.link_data = {}
        
        link_files = [
            "SINAS_link.csv",
            "CABI_link.csv", 
            "EPPO_link.csv",
            "DAISIE_link.csv",
            "all_usageKeys.csv"
        ]
        
        for filename in link_files:
            filepath = self.data_path / filename
            if filepath.exists():
                df = pd.read_csv(filepath, dtype={"usageKey": str})
                key = filename.replace(".csv", "").lower()
                self.link_data[key] = df
                logger.info(f"✓ Loaded {filename}: {len(df):,} rows")
            else:
                logger.warning(f"Link file not found: {filename}")
    
    def _load_occurrence_files(self):
        """Load occurrence/distribution files"""
        logger.info("Loading occurrence files...")
        
        # Check for subdirectory structure
        occurrences_dir = self.data_path / "occurrences"
        if not occurrences_dir.exists():
            occurrences_dir = self.data_path  # Files might be in root
        
        occurrence_files = {
            "first_records": "first_records.csv",
            "all_records": "all_records.csv"
        }
        
        self.occurrence_data = {}
        for key, filename in occurrence_files.items():
            filepath = occurrences_dir / filename
            if filepath.exists():
                df = pd.read_csv(filepath, dtype={"usageKey": str}, low_memory=False)
                self.occurrence_data[key] = df
                logger.info(f"✓ Loaded {filename}: {len(df):,} rows")
            else:
                logger.warning(f"Occurrence file not found: {filename}")
    
    def _load_gbif_data(self):
        """Load GBIF backbone taxonomic data"""
        logger.info("Loading GBIF data...")
        
        gbif_dir = self.data_path / "GBIF data"
        if not gbif_dir.exists():
            gbif_dir = self.data_path
        
        gbif_file = gbif_dir / "GBIF_backbone_invasive.csv"
        if gbif_file.exists():
            self.gbif_data = pd.read_csv(gbif_file, dtype={"usageKey": str})
            logger.info(f"✓ Loaded GBIF_backbone_invasive.csv: {len(self.gbif_data):,} rows")
        else:
            logger.warning("GBIF_backbone_invasive.csv not found")
            self.gbif_data = None
    
    def _load_eppo_data(self):
        """Load EPPO data files"""
        logger.info("Loading EPPO data...")
        
        eppo_dir = self.data_path / "EPPO data"
        if not eppo_dir.exists():
            eppo_dir = self.data_path
        
        eppo_files = [
            "EPPO_hosts.csv",
            "EPPO_names.csv", 
            "EPPO_categorization.csv"
        ]
        
        self.eppo_data = {}
        for filename in eppo_files:
            filepath = eppo_dir / filename
            if filepath.exists():
                df = pd.read_csv(filepath, dtype={"usageKey": str}, low_memory=False)
                key = filename.replace("EPPO_", "").replace(".csv", "")
                self.eppo_data[key] = df
                logger.info(f"✓ Loaded {filename}: {len(df):,} rows")
            else:
                logger.warning(f"EPPO file not found: {filename}")
    
    def _load_cabi_data(self):
        """Load CABI tables data"""
        logger.info("Loading CABI data...")
        
        cabi_dir = self.data_path / "CABI data" / "CABI_tables"
        if not cabi_dir.exists():
            # Try alternative structure
            cabi_dir = self.data_path / "CABI data"
            if not cabi_dir.exists():
                cabi_dir = self.data_path
        
        # All 20 CABI tables from appendix
        cabi_files = [
            "tohostPlants.csv",
            "tosymptomsOrSigns.csv", 
            "toimpactSummary.csv",
            "todistributionDatabaseTable.csv",
            "tonaturalEnemies.csv",
            "toplantTrade.csv",
            "towoodPackaging.csv",
            "tointroductions.csv",
            "topathwayCauses.csv",
            "tovectorsAndIntermediateHosts.csv",
            "tolinksToWebsites.csv",
            "toclimate.csv",
            "topathwayVectors.csv",
            "toenvironments.csv",
            "toairTemperature.csv",
            "tolatitudeAndAltitudeRanges.csv",
            "tothreatenedSpecies.csv",
            "torainfall.csv",
            "towaterTolerances.csv"
        ]
        
        self.cabi_data = {}
        for filename in cabi_files:
            filepath = cabi_dir / filename
            if filepath.exists():
                df = pd.read_csv(filepath, dtype={"usageKey": str}, low_memory=False)
                key = filename.replace(".csv", "").replace("to", "")
                self.cabi_data[key] = df
                logger.info(f"✓ Loaded {filename}: {len(df):,} rows")
            else:
                logger.warning(f"CABI file not found: {filename}")
    
    def _load_daisie_data(self):
        """Load DAISIE data files"""
        logger.info("Loading DAISIE data...")
        
        daisie_dir = self.data_path / "DAISIE data"
        if not daisie_dir.exists():
            daisie_dir = self.data_path
        
        daisie_files = [
            "DAISIE_vernacular_names.csv",
            "DAISIE_vectors.csv",
            "DAISIE_donor_area.csv", 
            "DAISIE_pathways.csv",
            "DAISIE_habitat.csv",
            "DAISIE_distribution.csv"
        ]
        
        self.daisie_data = {}
        for filename in daisie_files:
            filepath = daisie_dir / filename
            if filepath.exists():
                df = pd.read_csv(filepath, dtype={"usageKey": str}, low_memory=False)
                key = filename.replace("DAISIE_", "").replace(".csv", "")
                self.daisie_data[key] = df
                logger.info(f"✓ Loaded {filename}: {len(df):,} rows")
            else:
                logger.warning(f"DAISIE file not found: {filename}")
    
    def build_knowledge_graph(self):
        """Build the complete knowledge graph"""
        logger.info("Building knowledge graph...")
        
        # Step 1: Create core entity nodes
        self._create_species_nodes()
        self._create_country_nodes()
        self._create_host_nodes()
        self._create_pathway_nodes()
        self._create_vector_nodes()
        self._create_environment_nodes()
        self._create_climate_nodes()
        self._create_biogeographic_regions()
        self._create_common_name_nodes()
        
        # Step 2: Create relationships
        self._create_invasion_relationships()
        self._create_native_relationships()
        self._create_biological_relationships()
        self._create_geographic_relationships()
        self._create_name_relationships()
        
        # Step 3: Calculate statistics
        self._calculate_statistics()
        
        logger.info("Knowledge graph construction complete!")
    
    def _create_species_nodes(self):
        """Create Species nodes with full taxonomic information"""
        logger.info("Creating Species nodes...")
        
        # Start with GBIF backbone data for complete taxonomic info
        if self.gbif_data is not None:
            species_data = []
            
            for _, row in self.gbif_data.iterrows():
                species_info = {
                    'usageKey': str(row['usageKey']),
                    'scientificName': str(row.get('scientificName', '')),
                    'canonicalName': str(row.get('scientificName', '')),  # Will update from link files
                    'acceptedScientificName': str(row.get('acceptedScientificName', '')),
                    'taxonRank': str(row.get('taxonRank', '')),
                    'taxonomicStatus': str(row.get('taxonomicStatus', '')),
                    'numberOfOccurrences': int(row.get('numberOfOccurrences', 0)) if pd.notna(row.get('numberOfOccurrences')) else 0,
                    'iucnRedListCategory': str(row.get('iucnRedListCategory', '')),
                    'kingdom': str(row.get('kingdom', '')),
                    'phylum': str(row.get('phylum', '')),
                    'class': str(row.get('class', '')),
                    'order': str(row.get('order', '')),
                    'family': str(row.get('family', '')),
                    'genus': str(row.get('genus', '')),
                    'species': str(row.get('species', ''))
                }
                species_data.append(species_info)
            
            # Create species nodes in batches
            batch_size = 1000
            with self.driver.session() as session:
                for i in range(0, len(species_data), batch_size):
                    batch = species_data[i:i + batch_size]
                    session.run("""
                        UNWIND $species_batch as species
                        MERGE (s:Species {usageKey: species.usageKey})
                        SET s += species
                    """, species_batch=batch)
            
            self.stats['species'] = len(species_data)
            logger.info(f"✓ Created {len(species_data):,} Species nodes")
        else:
            logger.warning("No GBIF data - creating species from occurrence records")
            # Fallback: create from occurrence records
            if 'first_records' in self.occurrence_data:
                usage_keys = self.occurrence_data['first_records']['usageKey'].dropna().unique()
                species_data = [{'usageKey': str(uk)} for uk in usage_keys]
                
                with self.driver.session() as session:
                    session.run("""
                        UNWIND $species_batch as species
                        MERGE (s:Species {usageKey: species.usageKey})
                    """, species_batch=species_data)
                
                self.stats['species'] = len(species_data)
                logger.info(f"✓ Created {len(species_data):,} Species nodes from occurrence records")
    
    def _create_country_nodes(self):
        """Create Country nodes"""
        logger.info("Creating Country nodes...")
        
        countries = set()
        
        # Get countries from occurrence data
        if 'first_records' in self.occurrence_data:
            df = self.occurrence_data['first_records']
            if 'ISO3' in df.columns:
                countries.update(df['ISO3'].dropna().unique())
        
        # Get countries from EPPO categorization if available
        if 'categorization' in self.eppo_data:
            df = self.eppo_data['categorization']
            if 'isocode' in df.columns:
                # EPPO uses ISO2, we need to map to ISO3 or skip
                pass
        
        country_data = []
        for iso3 in countries:
            if len(str(iso3)) == 3:  # Valid ISO3 code
                country_info = {
                    'iso3': str(iso3),
                    'name': self._get_country_name(str(iso3)),
                    'continent': self._get_continent(str(iso3)),
                    'surveillanceCapacity': 'Medium',  # Default values
                    'tradeVolume': 'Medium',
                    'developmentStatus': 'Unknown'
                }
                country_data.append(country_info)
        
        with self.driver.session() as session:
            session.run("""
                UNWIND $countries as country
                MERGE (c:Country {iso3: country.iso3})
                SET c += country
            """, countries=country_data)
        
        self.stats['countries'] = len(country_data)
        logger.info(f"✓ Created {len(country_data):,} Country nodes")
    
    def _create_host_nodes(self):
        """Create Host nodes from EPPO and CABI data"""
        logger.info("Creating Host nodes...")
        
        hosts = set()
        
        # From EPPO hosts
        if 'hosts' in self.eppo_data:
            df = self.eppo_data['hosts']
            if 'full_name' in df.columns:
                hosts.update(df['full_name'].dropna().unique())
        
        # From CABI host plants
        if 'hostPlants' in self.cabi_data:
            df = self.cabi_data['hostPlants']
            if 'Plant name' in df.columns:
                hosts.update(df['Plant name'].dropna().unique())
        
        host_data = []
        for host_name in hosts:
            host_info = {
                'name': str(host_name),
                'scientificName': str(host_name),  # Assume scientific name
                'family': '',
                'eppoCode': '',
                'context': ''
            }
            host_data.append(host_info)
        
        with self.driver.session() as session:
            session.run("""
                UNWIND $hosts as host
                MERGE (h:Host {name: host.name})
                SET h += host
            """, hosts=host_data)
        
        self.stats['hosts'] = len(host_data)
        logger.info(f"✓ Created {len(host_data):,} Host nodes")
    
    def _create_pathway_nodes(self):
        """Create Pathway nodes"""
        logger.info("Creating Pathway nodes...")
        
        pathways = set()
        
        # From DAISIE pathways
        if 'pathways' in self.daisie_data:
            df = self.daisie_data['pathways']
            if 'pathway' in df.columns:
                pathways.update(df['pathway'].dropna().unique())
        
        # From CABI pathway causes
        if 'pathwayCauses' in self.cabi_data:
            df = self.cabi_data['pathwayCauses']
            if 'Cause' in df.columns:
                pathways.update(df['Cause'].dropna().unique())
        
        pathway_data = []
        for pathway_name in pathways:
            pathway_info = {
                'name': str(pathway_name),
                'category': self._categorize_pathway(str(pathway_name)),
                'source': 'DAISIE/CABI',
                'riskLevel': 'Unknown',
                'longDistance': False,
                'local': True
            }
            pathway_data.append(pathway_info)
        
        with self.driver.session() as session:
            session.run("""
                UNWIND $pathways as pathway
                MERGE (p:Pathway {name: pathway.name})
                SET p += pathway
            """, pathways=pathway_data)
        
        self.stats['pathways'] = len(pathway_data)
        logger.info(f"✓ Created {len(pathway_data):,} Pathway nodes")
    
    def _create_vector_nodes(self):
        """Create Vector nodes"""
        logger.info("Creating Vector nodes...")
        
        vectors = set()
        
        # From DAISIE vectors
        if 'vectors' in self.daisie_data:
            df = self.daisie_data['vectors']
            if 'vector' in df.columns:
                vectors.update(df['vector'].dropna().unique())
        
        # From CABI pathway vectors
        if 'pathwayVectors' in self.cabi_data:
            df = self.cabi_data['pathwayVectors']
            if 'Vector' in df.columns:
                vectors.update(df['Vector'].dropna().unique())
        
        vector_data = []
        for vector_name in vectors:
            vector_info = {
                'name': str(vector_name),
                'group': 'Unknown',
                'distribution': '',
                'vectorType': str(vector_name)
            }
            vector_data.append(vector_info)
        
        with self.driver.session() as session:
            session.run("""
                UNWIND $vectors as vector
                MERGE (v:Vector {name: vector.name})
                SET v += vector
            """, vectors=vector_data)
        
        self.stats['vectors'] = len(vector_data)
        logger.info(f"✓ Created {len(vector_data):,} Vector nodes")
    
    def _create_environment_nodes(self):
        """Create Environment nodes"""
        logger.info("Creating Environment nodes...")
        
        environments = set()
        
        # From CABI environments
        if 'environments' in self.cabi_data:
            df = self.cabi_data['environments']
            if 'Habitat' in df.columns:
                environments.update(df['Habitat'].dropna().unique())
        
        # From DAISIE habitat
        if 'habitat' in self.daisie_data:
            df = self.daisie_data['habitat']
            if 'habitat' in df.columns:
                environments.update(df['habitat'].dropna().unique())
        
        env_data = []
        for env_name in environments:
            env_info = {
                'name': str(env_name),
                'category': 'Unknown',
                'subCategory': 'Unknown',
                'habitatType': str(env_name),
                'eunisId': ''
            }
            env_data.append(env_info)
        
        with self.driver.session() as session:
            session.run("""
                UNWIND $environments as env
                MERGE (e:Environment {name: env.name})
                SET e += env
            """, environments=env_data)
        
        self.stats['environments'] = len(env_data)
        logger.info(f"✓ Created {len(env_data):,} Environment nodes")
    
    def _create_climate_nodes(self):
        """Create Climate nodes"""
        logger.info("Creating Climate nodes...")
        
        climates = set()
        
        # From CABI climate data
        if 'climate' in self.cabi_data:
            df = self.cabi_data['climate']
            if 'Climate' in df.columns:
                climates.update(df['Climate'].dropna().unique())
        
        climate_data = []
        for climate_code in climates:
            climate_info = {
                'koppenCode': str(climate_code),
                'description': str(climate_code),
                'classification': 'Koppen'
            }
            climate_data.append(climate_info)
        
        with self.driver.session() as session:
            session.run("""
                UNWIND $climates as climate
                MERGE (cl:Climate {koppenCode: climate.koppenCode})
                SET cl += climate
            """, climates=climate_data)
        
        self.stats['climates'] = len(climate_data)
        logger.info(f"✓ Created {len(climate_data):,} Climate nodes")
    
    def _create_biogeographic_regions(self):
        """Create BiogeographicRegion nodes"""
        logger.info("Creating BiogeographicRegion nodes...")
        
        regions = [
            'Nearctic', 'Neotropical', 'Palearctic', 'Afrotropic',
            'Indomalayan', 'Australasian', 'Antarctic'
        ]
        
        region_data = []
        for region_name in regions:
            region_info = {
                'name': region_name,
                'type': 'Biogeographic'
            }
            region_data.append(region_info)
        
        with self.driver.session() as session:
            session.run("""
                UNWIND $regions as region
                MERGE (r:BiogeographicRegion {name: region.name})
                SET r += region
            """, regions=region_data)
        
        self.stats['biogeographic_regions'] = len(region_data)
        logger.info(f"✓ Created {len(region_data):,} BiogeographicRegion nodes")
    
    def _create_common_name_nodes(self):
        """Create CommonName nodes"""
        logger.info("Creating CommonName nodes...")
        
        common_names = []
        
        # From EPPO names
        if 'names' in self.eppo_data:
            df = self.eppo_data['names']
            if all(col in df.columns for col in ['usageKey', 'fullname', 'isolang']):
                for _, row in df.iterrows():
                    if pd.notna(row['fullname']):
                        name_info = {
                            'id': f"{row['usageKey']}_{row['fullname']}_{row.get('isolang', 'unknown')}",
                            'name': str(row['fullname']),
                            'language': str(row.get('isolang', 'unknown')),
                            'isPreferred': row.get('preferred', False),
                            'source': 'EPPO'
                        }
                        common_names.append(name_info)
        
        # From DAISIE vernacular names
        if 'vernacular_names' in self.daisie_data:
            df = self.daisie_data['vernacular_names']
            if all(col in df.columns for col in ['usageKey', 'name', 'language']):
                for _, row in df.iterrows():
                    if pd.notna(row['name']):
                        name_info = {
                            'id': f"{row['usageKey']}_{row['name']}_{row.get('language', 'unknown')}",
                            'name': str(row['name']),
                            'language': str(row.get('language', 'unknown')),
                            'isPreferred': False,
                            'source': 'DAISIE'
                        }
                        common_names.append(name_info)
        
        if common_names:
            with self.driver.session() as session:
                session.run("""
                    UNWIND $names as name
                    MERGE (cn:CommonName {id: name.id})
                    SET cn += name
                """, names=common_names)
            
            self.stats['common_names'] = len(common_names)
            logger.info(f"✓ Created {len(common_names):,} CommonName nodes")
    
    def _create_invasion_relationships(self):
        """Create FIRST_RECORDED_IN relationships"""
        logger.info("Creating invasion relationships...")
        
        if 'first_records' not in self.occurrence_data:
            logger.error("first_records.csv not loaded")
            return
        
        df = self.occurrence_data['first_records']
        
        # Clean data and create relationships in batches
        batch_size = 1000
        created_count = 0
        
        with self.driver.session() as session:
            for i in range(0, len(df), batch_size):
                batch = df.iloc[i:i + batch_size]
                relationships = []
                
                for _, row in batch.iterrows():
                    if pd.notna(row['usageKey']) and pd.notna(row['ISO3']):
                        rel_data = {
                            'usageKey': str(row['usageKey']),
                            'iso3': str(row['ISO3']),
                            'year': int(row['year']) if pd.notna(row['year']) else None,
                            'type': str(row.get('Type', '')),
                            'source': str(row.get('Source', 'Unknown')),
                            'reference': str(row.get('Reference', '')),
                            'native': row.get('Native') if pd.notna(row.get('Native')) else None
                        }
                        relationships.append(rel_data)
                
                if relationships:
                    session.run("""
                        UNWIND $rels as rel
                        MATCH (s:Species {usageKey: rel.usageKey})
                        MATCH (c:Country {iso3: rel.iso3})
                        MERGE (s)-[r:FIRST_RECORDED_IN]->(c)
                        SET r.year = rel.year,
                            r.type = rel.type,
                            r.source = rel.source,
                            r.reference = rel.reference,
                            r.native = rel.native
                    """, rels=relationships)
                    
                    created_count += len(relationships)
        
        self.stats['invasion_relationships'] = created_count
        logger.info(f"✓ Created {created_count:,} invasion relationships")
    
    def _create_native_relationships(self):
        """Create NATIVE_TO relationships"""
        logger.info("Creating native range relationships...")
        
        # This would use native range data if available
        # For now, we'll create from the invasion records where Native=True
        created_count = 0
        
        if 'first_records' in self.occurrence_data:
            df = self.occurrence_data['first_records']
            native_records = df[df.get('Native') == True]
            
            if not native_records.empty:
                with self.driver.session() as session:
                    for _, row in native_records.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['ISO3']):
                            session.run("""
                                MATCH (s:Species {usageKey: $usageKey})
                                MATCH (c:Country {iso3: $iso3})
                                MERGE (s)-[r:NATIVE_TO]->(c)
                                SET r.source = $source,
                                    r.reference = $reference
                            """, 
                            usageKey=str(row['usageKey']),
                            iso3=str(row['ISO3']),
                            source=str(row.get('Source', 'Unknown')),
                            reference=str(row.get('Reference', ''))
                            )
                            created_count += 1
        
        self.stats['native_relationships'] = created_count
        logger.info(f"✓ Created {created_count:,} native range relationships")
    
    def _create_biological_relationships(self):
        """Create biological relationships (hosts, pathways, vectors, environments)"""
        logger.info("Creating biological relationships...")
        
        relationship_count = 0
        
        with self.driver.session() as session:
            # Species-Host relationships from EPPO
            if 'hosts' in self.eppo_data:
                df = self.eppo_data['hosts']
                if 'usageKey' in df.columns and 'full_name' in df.columns:
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['full_name']):
                            try:
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (h:Host {name: $host})
                                    MERGE (s)-[r:FEEDS_ON]->(h)
                                    SET r.context = $context,
                                        r.labelclass = $labelclass,
                                        r.specificity = 'Unknown'
                                """, 
                                usageKey=str(row['usageKey']),
                                host=str(row['full_name']),
                                context=str(row.get('labelclass', '')),
                                labelclass=str(row.get('labelclass', ''))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
            
            # Species-Host relationships from CABI
            if 'hostPlants' in self.cabi_data:
                df = self.cabi_data['hostPlants']
                if 'usageKey' in df.columns and 'Plant name' in df.columns:
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['Plant name']):
                            try:
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (h:Host {name: $host})
                                    MERGE (s)-[r:FEEDS_ON]->(h)
                                    SET r.context = $context,
                                        r.family = $family
                                """,
                                usageKey=str(row['usageKey']),
                                host=str(row['Plant name']),
                                context=str(row.get('Context', '')),
                                family=str(row.get('Family', ''))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
            
            # Species-Pathway relationships from DAISIE
            if 'pathways' in self.daisie_data:
                df = self.daisie_data['pathways']
                if 'usageKey' in df.columns and 'pathway' in df.columns:
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['pathway']):
                            try:
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (p:Pathway {name: $pathway})
                                    MERGE (s)-[r:USES_PATHWAY]->(p)
                                    SET r.notes = $notes,
                                        r.source = 'DAISIE'
                                """,
                                usageKey=str(row['usageKey']),
                                pathway=str(row['pathway']),
                                notes=str(row.get('notes', ''))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
            
            # Species-Pathway relationships from CABI
            if 'pathwayCauses' in self.cabi_data:
                df = self.cabi_data['pathwayCauses']
                if 'usageKey' in df.columns and 'Cause' in df.columns:
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['Cause']):
                            try:
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (p:Pathway {name: $pathway})
                                    MERGE (s)-[r:USES_PATHWAY]->(p)
                                    SET r.notes = $notes,
                                        r.longDistance = $longDistance,
                                        r.local = $local,
                                        r.source = 'CABI'
                                """,
                                usageKey=str(row['usageKey']),
                                pathway=str(row['Cause']),
                                notes=str(row.get('Notes', '')),
                                longDistance=row.get('Long Distance') == 'Yes',
                                local=row.get('Local') == 'Yes'
                                )
                                relationship_count += 1
                            except Exception:
                                pass
            
            # Species-Vector relationships from DAISIE
            if 'vectors' in self.daisie_data:
                df = self.daisie_data['vectors']
                if 'usageKey' in df.columns and 'vector' in df.columns:
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['vector']):
                            try:
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (v:Vector {name: $vector})
                                    MERGE (s)-[r:VECTORED_BY]->(v)
                                    SET r.notes = $notes,
                                        r.source = 'DAISIE'
                                """,
                                usageKey=str(row['usageKey']),
                                vector=str(row['vector']),
                                notes=str(row.get('notes', ''))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
            
            # Species-Environment relationships from CABI
            if 'environments' in self.cabi_data:
                df = self.cabi_data['environments']
                if 'usageKey' in df.columns and 'Habitat' in df.columns:
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['Habitat']):
                            try:
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (e:Environment {name: $habitat})
                                    MERGE (s)-[r:INHABITS]->(e)
                                    SET r.presence = $presence,
                                        r.status = $status,
                                        r.category = $category
                                """,
                                usageKey=str(row['usageKey']),
                                habitat=str(row['Habitat']),
                                presence=str(row.get('Presence', '')),
                                status=str(row.get('Status', '')),
                                category=str(row.get('Category', ''))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
            
            # Species-Climate relationships from CABI
            if 'climate' in self.cabi_data:
                df = self.cabi_data['climate']
                if 'usageKey' in df.columns and 'Climate' in df.columns:
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['Climate']):
                            try:
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (cl:Climate {koppenCode: $climate})
                                    MERGE (s)-[r:PREFERS_CLIMATE]->(cl)
                                    SET r.status = $status,
                                        r.description = $description
                                """,
                                usageKey=str(row['usageKey']),
                                climate=str(row['Climate']),
                                status=str(row.get('Status', '')),
                                description=str(row.get('Description', ''))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
        
        self.stats['biological_relationships'] = relationship_count
        logger.info(f"✓ Created {relationship_count:,} biological relationships")
    
    def _create_geographic_relationships(self):
        """Create geographic relationships between countries and regions"""
        logger.info("Creating geographic relationships...")
        
        # Simple mapping of countries to biogeographic regions
        country_region_mapping = {
            'USA': 'Nearctic', 'CAN': 'Nearctic', 'MEX': 'Neotropical',
            'GBR': 'Palearctic', 'DEU': 'Palearctic', 'FRA': 'Palearctic',
            'ITA': 'Palearctic', 'ESP': 'Palearctic', 'RUS': 'Palearctic',
            'CHN': 'Palearctic', 'JPN': 'Palearctic', 'IND': 'Indomalayan',
            'AUS': 'Australasian', 'BRA': 'Neotropical', 'ARG': 'Neotropical'
        }
        
        relationship_count = 0
        with self.driver.session() as session:
            for country_iso3, region_name in country_region_mapping.items():
                try:
                    session.run("""
                        MATCH (c:Country {iso3: $iso3})
                        MATCH (r:BiogeographicRegion {name: $region})
                        MERGE (c)-[:BELONGS_TO]->(r)
                    """, iso3=country_iso3, region=region_name)
                    relationship_count += 1
                except Exception:
                    pass
        
        self.stats['geographic_relationships'] = relationship_count
        logger.info(f"✓ Created {relationship_count:,} geographic relationships")
    
    def _create_name_relationships(self):
        """Create relationships between species and common names"""
        logger.info("Creating name relationships...")
        
        relationship_count = 0
        
        with self.driver.session() as session:
            # EPPO names
            if 'names' in self.eppo_data:
                df = self.eppo_data['names']
                if all(col in df.columns for col in ['usageKey', 'fullname', 'isolang']):
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['fullname']):
                            try:
                                name_id = f"{row['usageKey']}_{row['fullname']}_{row.get('isolang', 'unknown')}"
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (cn:CommonName {id: $nameId})
                                    MERGE (s)-[r:KNOWN_AS]->(cn)
                                    SET r.language = $language,
                                        r.isPreferred = $isPreferred,
                                        r.source = 'EPPO'
                                """,
                                usageKey=str(row['usageKey']),
                                nameId=name_id,
                                language=str(row.get('isolang', 'unknown')),
                                isPreferred=bool(row.get('preferred', False))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
            
            # DAISIE vernacular names
            if 'vernacular_names' in self.daisie_data:
                df = self.daisie_data['vernacular_names']
                if all(col in df.columns for col in ['usageKey', 'name', 'language']):
                    for _, row in df.iterrows():
                        if pd.notna(row['usageKey']) and pd.notna(row['name']):
                            try:
                                name_id = f"{row['usageKey']}_{row['name']}_{row.get('language', 'unknown')}"
                                session.run("""
                                    MATCH (s:Species {usageKey: $usageKey})
                                    MATCH (cn:CommonName {id: $nameId})
                                    MERGE (s)-[r:KNOWN_AS]->(cn)
                                    SET r.language = $language,
                                        r.isPreferred = false,
                                        r.source = 'DAISIE'
                                """,
                                usageKey=str(row['usageKey']),
                                nameId=name_id,
                                language=str(row.get('language', 'unknown'))
                                )
                                relationship_count += 1
                            except Exception:
                                pass
        
        self.stats['name_relationships'] = relationship_count
        logger.info(f"✓ Created {relationship_count:,} name relationships")
    
    def _calculate_statistics(self):
        """Calculate and display final statistics"""
        logger.info("Calculating final statistics...")
        
        with self.driver.session() as session:
            # Node counts
            node_result = session.run("""
                MATCH (n)
                RETURN labels(n)[0] as label, COUNT(n) as count
                ORDER BY count DESC
            """)
            
            # Relationship counts
            rel_result = session.run("""
                MATCH ()-[r]->()
                RETURN type(r) as relationship, COUNT(r) as count
                ORDER BY count DESC
            """)
            
            # Total counts
            total_nodes = session.run("MATCH (n) RETURN COUNT(n) as count").single()['count']
            total_rels = session.run("MATCH ()-[r]->() RETURN COUNT(r) as count").single()['count']
        
        print("\n" + "=" * 60)
        print("🎉 GIATAR Knowledge Graph Statistics")
        print("=" * 60)
        print(f"Total Nodes: {total_nodes:,}")
        print(f"Total Relationships: {total_rels:,}")
        print("\nNode Types:")
        
        for record in node_result:
            print(f"  {record['label']:20s}: {record['count']:,}")
        
        print("\nRelationship Types:")
        for record in rel_result:
            print(f"  {record['relationship']:20s}: {record['count']:,}")
        
        print("\n" + "=" * 60)
    
    # Helper methods
    def _get_country_name(self, iso3: str) -> str:
        """Simple country name mapping"""
        mapping = {
            'USA': 'United States', 'GBR': 'United Kingdom', 'DEU': 'Germany',
            'FRA': 'France', 'ITA': 'Italy', 'ESP': 'Spain', 'CAN': 'Canada',
            'AUS': 'Australia', 'JPN': 'Japan', 'CHN': 'China', 'IND': 'India',
            'BRA': 'Brazil', 'MEX': 'Mexico', 'RUS': 'Russia', 'ARG': 'Argentina'
        }
        return mapping.get(iso3, iso3)
    
    def _get_continent(self, iso3: str) -> str:
        """Simple continent mapping"""
        mapping = {
            'USA': 'North America', 'CAN': 'North America', 'MEX': 'North America',
            'GBR': 'Europe', 'DEU': 'Europe', 'FRA': 'Europe', 'ITA': 'Europe',
            'ESP': 'Europe', 'RUS': 'Europe', 'CHN': 'Asia', 'JPN': 'Asia',
            'IND': 'Asia', 'AUS': 'Oceania', 'BRA': 'South America', 'ARG': 'South America'
        }
        return mapping.get(iso3, 'Unknown')
    
    def _categorize_pathway(self, pathway: str) -> str:
        """Categorize pathway into broad categories"""
        pathway_lower = pathway.lower()
        if any(word in pathway_lower for word in ['trade', 'horticulture', 'agriculture', 'crop', 'ornamental']):
            return 'Trade'
        elif any(word in pathway_lower for word in ['transport', 'ship', 'plane', 'vehicle', 'mail']):
            return 'Transport'
        elif any(word in pathway_lower for word in ['natural', 'wind', 'water', 'self']):
            return 'Natural'
        else:
            return 'Other'


def main():
    """Main function to build the GIATAR knowledge graph"""
    
    # Configuration
    NEO4J_URI = "<NEO4J_URI>"
    NEO4J_USERNAME = "<NEO4J_USERNAME>"
    NEO4J_PASSWORD = "<NEO4J_PASSWORD>"
    GIATAR_DATA_PATH = "<GIATAR_DATA_PATH>"  # Path to extracted GIATAR dataset
    
    try:
        with GIATARKnowledgeGraphBuilder(NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD) as kg:
            
            print("🌍 GIATAR Knowledge Graph Builder")
            print("=" * 50)
            
            # Clear existing data?
            clear_db = input("Clear existing database? (y/n): ").lower().strip() == 'y'
            if clear_db:
                kg.clear_database()
            
            # Setup schema
            kg.setup_schema()
            
            # Load data
            kg.load_data(GIATAR_DATA_PATH)
            
            # Build knowledge graph
            kg.build_knowledge_graph()
            
            print("\n✅ Knowledge Graph built successfully!")
            print("\n🔗 You can now:")
            print("1. Open Neo4j Browser: http://localhost:7474")
            print("2. Test basic query: MATCH (n) RETURN labels(n), COUNT(n)")
            print("3. Test author's query equivalent:")
            print("   MATCH (s:Species {canonicalName: 'Tuta absoluta'})-[:FIRST_RECORDED_IN]->(c:Country)")
            print("   RETURN s.canonicalName, c.name, c.iso3")
            print("4. Test complex graph query:")
            print("   MATCH (s:Species)-[:FEEDS_ON]->(h:Host)<-[:FEEDS_ON]-(s2:Species)")
            print("   WHERE s <> s2 RETURN s.canonicalName, h.name, s2.canonicalName LIMIT 10")
            
    except Exception as e:
        logger.error(f"❌ Failed to build knowledge graph: {e}")
        print("\nTroubleshooting:")
        print("1. Ensure Neo4j is running")
        print("2. Check GIATAR dataset path")
        print("3. Verify Neo4j credentials")
        print("4. Check Neo4j logs for errors")


if __name__ == "__main__":
    main()