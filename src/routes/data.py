from fastapi import FastAPI, APIRouter , Depends , UploadFile ,status , Request
from fastapi.responses import JSONResponse
import os
from helpers.config import get_settings , Settings
from controllers import ProjectController, DataController , ProcessController
import aiofiles
from models import ResponseSignal
import logging
from .schemes.data import ProcessRequest
from models.ProjectModel import ProjectModel
from models.ChunkModel import ChunkModel
from models.db_schemes import DataChunk 



logger = logging.getLogger("uvicorn.error")

data_router = APIRouter(
    prefix = "/api/v1/data",
    tags =["V1","Data"]
    )

@data_router.post("/upload/{project_id}")
async def upload_data(request : Request ,file : UploadFile , project_id : str, app_config : Settings = Depends(get_settings)
                      ):

    project_model = await ProjectModel.create_instance (db_client= request.app.db_client)

    project = await project_model.get_project_or_insert_one(project_id= project_id)


    data_controller = DataController()
    is_valid , signal = data_controller.validate_upload_file(file=file)

    if not is_valid:
        return JSONResponse(
            status_code = status.HTTP_400_BAD_REQUEST,
            content = {
                "signal" : signal
            }
        )

    project_path = ProjectController().get_project_path(project_id=project_id)
    file_path , file_id = data_controller.genereate_unique_filepath(
        orig_file_name = file.filename,
        project_id = project_id
    )
    try :

        async with aiofiles.open(file_path,"wb") as f:
            while chunck := await  file.read(app_config.FILE_CHUNK_SIZE):
                await f.write(chunck)
    except Exception as e:
        logger.error(f"while uploading file {file.filename} for project {project_id} : {str(e)}")
        return JSONResponse(
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR,
            content = {
                "signal" : ResponseSignal.FILE_UPLOAD_FAILED.value
                # "error" : str(e)
            }
        )

    return JSONResponse(
        content = {
            "signal" : ResponseSignal.FILE_UPLOAD_SUCCESS.value,
            "file_id": file_id,
            # "project_id" : str(project._id ) the user don't need to see this
        }
    )




@data_router.post("/process/{project_id}")

async def process_endpoint(request: Request , project_id : str , process_request : ProcessRequest):
    project_model = await ProjectModel.create_instance(db_client= request.app.db_client)
    project = await project_model.get_project_or_insert_one(project_id= project_id) 

    file_id = process_request.file_id
    chunk_size= process_request.chunk_size
    overlap_size = process_request.overlap_size

    do_reset = process_request.do_reset


    process_controller = ProcessController(project_id=project_id)

    file_content= process_controller.get_file_content(file_id= file_id)

    file_chunks = process_controller.process_file_content(file_content=file_content,
                                                          file_id=file_id,
                                                          chunk_size=chunk_size,
                                                          overlap_size=overlap_size)
    if file_chunks is None or len(file_chunks) == 0 :
        return JSONResponse(
            status_code = status.HTTP_400_BAD_REQUEST,
            content = {
                "signal" : ResponseSignal.PROCESSING_FAILED.value
            }
        )

    file_chunks_records = [ 
        DataChunk(
            chunk_text= chunk.page_content,
            chunk_metadata=chunk.metadata,
            chunk_order=i+1,
            chunk_project_id=project.id
        )
        for i, chunk in enumerate(file_chunks)
    ]

    chunk_model = await ChunkModel.create_instance(db_client= request.app.db_client)

    if do_reset == 1 :
        _ = await chunk_model.delete_chunks_by_project_id(project_id=project.id)
    

    no_records  = await chunk_model.insert_many_chunks(file_chunks_records)

    return JSONResponse(
        content = {
            "signal" : ResponseSignal.PROCESSING_SUCCESS.value,
            "inserted_chunks": no_records
        }
    )