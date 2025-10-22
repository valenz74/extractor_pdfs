#!/usr/bin/env python3
"""
EXTRACTOR MASIVO DE METADATOS PDF A CSV - VERSIÓN SIN DUPLICADOS
Procesa todos los PDFs en una carpeta y genera reporte CSV
"""

import os
import csv
import hashlib
from datetime import datetime
from pathlib import Path
import sys
import subprocess

# Intentar importar PyPDF2 al inicio
try:
    import PyPDF2
    PDF_LIB_AVAILABLE = True
except ImportError:
    PDF_LIB_AVAILABLE = False

class PDFMetadataExtractor:
    def __init__(self):
        self.total_processed = 0
        self.errors = 0
        self.processed_files = set()  # Para evitar duplicados
    
    def extract_pdf_metadata(self, pdf_path):
        """Extrae metadatos de un archivo PDF"""
        # Verificar si ya procesamos este archivo (por hash o nombre)
        file_hash = self.calculate_sha256_hash(pdf_path)
        if file_hash in self.processed_files:
            return None  # Saltar archivo duplicado
            
        self.processed_files.add(file_hash)
        
        metadata = {
            'file_name': pdf_path.name,
            'file_path': str(pdf_path),
            'file_size_bytes': pdf_path.stat().st_size,
            'system_creation_date': datetime.fromtimestamp(pdf_path.stat().st_ctime).strftime('%Y-%m-%d %H:%M:%S'),
            'pdf_create_date': 'No disponible',
            'pdf_creator': 'No disponible',
            'pdf_producer': 'No disponible',
            'pdf_author': 'No disponible',
            'pdf_title': 'No disponible',
            'pdf_version': 'No disponible',
            'sha256_hash': file_hash,
            'extraction_status': 'Éxito',
            'error_message': ''
        }
        
        # Extraer metadatos del PDF si PyPDF2 está disponible
        if PDF_LIB_AVAILABLE:
            try:
                with open(pdf_path, 'rb') as file:
                    pdf_reader = PyPDF2.PdfReader(file)
                    
                    if hasattr(pdf_reader, 'metadata') and pdf_reader.metadata:
                        meta = pdf_reader.metadata
                        
                        metadata['pdf_creator'] = str(meta.get('/Creator', 'No disponible')).lstrip('/')
                        metadata['pdf_producer'] = str(meta.get('/Producer', 'No disponible')).lstrip('/')
                        metadata['pdf_author'] = str(meta.get('/Author', 'No disponible')).lstrip('/')
                        metadata['pdf_title'] = str(meta.get('/Title', 'No disponible')).lstrip('/')
                        
                        create_date = meta.get('/CreationDate', '')
                        if create_date:
                            metadata['pdf_create_date'] = self.parse_pdf_date(create_date)
                    
                    if hasattr(pdf_reader, 'pdf_header'):
                        metadata['pdf_version'] = str(pdf_reader.pdf_header)
                        
            except Exception as e:
                metadata['extraction_status'] = 'Error'
                metadata['error_message'] = f'Error PDF: {str(e)}'
                self.errors += 1
        
        self.total_processed += 1
        return metadata
    
    def calculate_sha256_hash(self, file_path):
        """Calcula hash SHA-256 completo del archivo"""
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest()
        except Exception as e:
            return f"Error: {str(e)}"
    
    def parse_pdf_date(self, pdf_date_str):
        """Convierte fecha de formato PDF a formato legible"""
        try:
            if pdf_date_str.startswith('D:'):
                date_str = pdf_date_str[2:]
                year = date_str[:4]
                month = date_str[4:6] if len(date_str) >= 6 else '01'
                day = date_str[6:8] if len(date_str) >= 8 else '01'
                hour = date_str[8:10] if len(date_str) >= 10 else '00'
                minute = date_str[10:12] if len(date_str) >= 12 else '00'
                second = date_str[12:14] if len(date_str) >= 14 else '00'
                
                return f"{year}-{month}-{day} {hour}:{minute}:{second}"
        except:
            pass
        
        return pdf_date_str
    
    def process_directory(self, directory_path, output_csv):
        """Procesa todos los PDFs en un directorio y genera CSV"""
        directory = Path(directory_path)
        
        if not directory.exists():
            print(f"❌ Error: El directorio {directory_path} no existe")
            return False
        
        # Buscar todos los archivos PDF (sin duplicados por nombre)
        pdf_files = []
        seen_names = set()
        
        for pdf_file in directory.glob("*.pdf"):
            if pdf_file.name.lower() not in seen_names:
                seen_names.add(pdf_file.name.lower())
                pdf_files.append(pdf_file)
        
        # También buscar .PDF (mayúsculas) pero evitar duplicados
        for pdf_file in directory.glob("*.PDF"):
            if pdf_file.name.lower() not in seen_names:
                seen_names.add(pdf_file.name.lower())
                pdf_files.append(pdf_file)
        
        if not pdf_files:
            print(f"❌ No se encontraron archivos PDF en {directory_path}")
            return False
        
        print(f"📁 Directorio: {directory_path}")
        print(f"📄 Encontrados {len(pdf_files)} archivos PDF (sin duplicados)")
        print("⏳ Procesando... Esto puede tomar varios minutos para muchos archivos.")
        print("-" * 60)
        
        # Procesar todos los PDFs
        all_metadata = []
        duplicates_found = 0
        
        for i, pdf_file in enumerate(pdf_files, 1):
            print(f"🔍 Procesando {i}/{len(pdf_files)}: {pdf_file.name}")
            metadata = self.extract_pdf_metadata(pdf_file)
            
            if metadata is None:
                print(f"   ⚠️  Saltando duplicado: {pdf_file.name}")
                duplicates_found += 1
            else:
                all_metadata.append(metadata)
        
        # Escribir archivo CSV
        self.write_csv_output(all_metadata, output_csv)
        
        # Mostrar resumen
        self.show_summary(len(pdf_files), output_csv, duplicates_found)
        
        return True
    
    def write_csv_output(self, metadata_list, output_path):
        """Escribe los metadatos en un archivo CSV"""
        if not metadata_list:
            print("❌ No hay datos para escribir en el CSV")
            return
        
        # Definir campos del CSV (en el orden deseado)
        fieldnames = [
            'file_name',
            'pdf_create_date', 
            'pdf_creator',
            'pdf_producer',
            'sha256_hash',
            'file_size_bytes',
            'system_creation_date',
            'pdf_author',
            'pdf_title',
            'pdf_version',
            'file_path',
            'extraction_status',
            'error_message'
        ]
        
        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                for metadata in metadata_list:
                    writer.writerow(metadata)
            
            print(f"✅ CSV generado exitosamente: {output_path}")
            
        except Exception as e:
            print(f"❌ Error escribiendo CSV: {e}")
    
    def show_summary(self, total_files, output_path, duplicates_found):
        """Muestra resumen del procesamiento"""
        print("\n" + "=" * 60)
        print("📊 RESUMEN DEL PROCESAMIENTO")
        print("=" * 60)
        print(f"📄 Archivos PDF encontrados: {total_files}")
        print(f"🔄 Duplicados detectados: {duplicates_found}")
        print(f"✅ Archivos únicos procesados: {self.total_processed}")
        print(f"❌ Archivos con errores: {self.errors}")
        print(f"💾 Archivo CSV generado: {output_path}")
        
        if os.path.exists(output_path):
            print(f"📏 Tamaño del CSV: {Path(output_path).stat().st_size:,} bytes")
        
        if duplicates_found > 0:
            print(f"\n⚠️  Se encontraron {duplicates_found} archivos duplicados (mismo contenido)")
            print("   Solo se incluyeron una vez en el CSV")

def install_pypdf2():
    """Instala PyPDF2 si no está disponible"""
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "PyPDF2"])
        global PDF_LIB_AVAILABLE
        import PyPDF2
        PDF_LIB_AVAILABLE = True
        print("✅ PyPDF2 instalado correctamente")
        return True
    except Exception as e:
        print(f"❌ Error instalando PyPDF2: {e}")
        return False

def main():
    print("=== EXTRACTOR MASIVO DE METADATOS PDF ===")
    print("Genera reporte CSV con Create Date, Creator, Producer y Hash SHA-256")
    print("=" * 60)
    
    # Verificar e instalar PyPDF2 si es necesario
    global PDF_LIB_AVAILABLE
    if not PDF_LIB_AVAILABLE:
        print("❌ PyPDF2 no está instalado.")
        print("📦 Intentando instalación automática...")
        if not install_pypdf2():
            print("💡 Ejecuta manualmente: pip install PyPDF2")
            return
    
    # Configurar rutas
    target_directory = "C:\\documentospdfs"
    output_csv = os.path.join(target_directory, "metadatos.csv")
    
    # Verificar si el directorio existe
    if not os.path.exists(target_directory):
        print(f"❌ El directorio {target_directory} no existe.")
        print("💡 Creando directorio...")
        try:
            os.makedirs(target_directory, exist_ok=True)
            print(f"✅ Directorio creado: {target_directory}")
            print(f"📁 Por favor, coloca tus archivos PDF en esta carpeta y ejecuta nuevamente.")
            return
        except Exception as e:
            print(f"❌ Error creando directorio: {e}")
            return
    
    # Procesar directorio
    extractor = PDFMetadataExtractor()
    success = extractor.process_directory(target_directory, output_csv)
    
    if success:
        print(f"\n🎉 ¡Procesamiento completado!")
        print(f"📊 Revisa el archivo: {output_csv}")
        print("\n💡 Puedes abrir el CSV con Excel o cualquier editor de hojas de cálculo")
    else:
        print("\n💡 Solución de problemas:")
        print("1. Verifica que la carpeta C:\\documentospdfs exista")
        print("2. Asegúrate de que hay archivos PDF en la carpeta")
        print("3. Ejecuta el script como administrador si hay problemas de permisos")

if __name__ == "__main__":
    main()