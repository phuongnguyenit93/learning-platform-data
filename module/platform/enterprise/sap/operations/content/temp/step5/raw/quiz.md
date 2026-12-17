Câu 1: Khi nhiều người dùng báo SAP GUI chậm và work process bận, nhiệm vụ nào thuộc quản trị SAP Basis?
A. Rà sơ đồ định khoản FI nhằm thay đổi cấu hình tài khoản tổng hợp.
B. Kiểm tra năng lực application server và trạng thái work process.
C. Sửa logic tính giá trong mã ABAP của giao dịch bán hàng.
D. Điều chỉnh công thức tính nhu cầu vật tư của bộ phận sản xuất.
Đáp án đúng: B

Câu 2: Trong một hệ thống SAP ABAP, client thường giúp tổ chức dữ liệu và cấu hình theo cách nào?
A. Tạo máy chủ HANA độc lập cho từng phòng ban thuộc doanh nghiệp.
B. Tách dữ liệu ứng dụng và cấu hình phụ thuộc client trong cùng hệ.
C. Tự động cô lập hoàn toàn mọi cấu hình cross-client giữa các đơn vị.
D. Chuyển chương trình ABAP thành các tiến trình chạy ngoài hệ thống.
Đáp án đúng: B

Câu 3: Một doanh nghiệp dùng cảnh quan DEV, QAS và PRD; trách nhiệm chính của QAS trước transport lên PRD là gì?
A. Tiếp nhận giao dịch sản xuất rồi sao chép định kỳ về DEV.
B. Chỉ giữ bản sao dự phòng để phục hồi khi PRD gặp lỗi.
C. Tạo mọi thay đổi cấu hình gốc trực tiếp trên hệ thống QAS.
D. Xác minh thay đổi bằng kiểm thử tích hợp và nghiệm thu phù hợp.
Đáp án đúng: D

Câu 4: Đội phát triển muốn quản lý việc chuyển thay đổi cấu hình từ DEV sang QAS và PRD; công cụ SAP Basis nào phù hợp?
A. Dùng SM37 để thiết lập việc nhập transport theo lịch job nền.
B. Dùng ST22 để phát hành cấu hình từ client sang production.
C. Dùng SU53 để so sánh bản transport trên các môi trường.
D. Dùng STMS để quản lý miền transport và tuyến nhập yêu cầu.
Đáp án đúng: D

Câu 5: Hai transport chứa đối tượng phụ thuộc nhau cần lên PRD; nguyên tắc sắp xếp nào phù hợp nhất?
A. Nhập theo thứ tự phụ thuộc đã kiểm chứng trên QAS trước đó.
B. Nhập theo ngày tạo yêu cầu mà không xét quan hệ đối tượng.
C. Nhập bản mới nhất trước rồi đảo thứ tự nếu gặp lỗi runtime.
D. Nhập mọi yêu cầu đồng thời để tránh khoảng thời gian chờ.
Đáp án đúng: A

Câu 6: Một transport báo lỗi khi nhập vào QAS, trong khi người thực hiện muốn tiếp tục nhập PRD; cách xử lý nào đúng?
A. Kiểm tra log và return code, sửa lỗi rồi kiểm thử lại QAS.
B. Cho PRD nhập trước để xác định liệu lỗi chỉ xuất hiện ở QAS.
C. Xác nhận transport thành công nếu file transport đã được tạo.
D. Gỡ bỏ toàn bộ thay đổi cũ trên PRD trước khi đọc lỗi nhập.
Đáp án đúng: A

Câu 7: Một thiết lập SAP thay đổi dữ liệu cho nhiều client; bước rà soát quan trọng trước transport là gì?
A. Giả định mọi cấu hình được transport đều chỉ ảnh hưởng một client.
B. Xác định đối tượng cross-client và đánh giá phạm vi tác động.
C. Sao chép người dùng giữa các client để đồng bộ cấu hình mới.
D. Chỉ thử trong một client DEV rồi bỏ bước phân tích phạm vi.
Đáp án đúng: B

Câu 8: Quản trị viên phát hiện cấu hình sản xuất thay đổi mà không có bằng chứng phê duyệt; kiểm soát nào nên bổ sung?
A. Cho mọi developer quyền import trực tiếp để giảm thời gian chờ.
B. Thực hiện thay đổi bằng tài khoản kỹ thuật chung không ghi người dùng.
C. Chỉ so sánh thời gian restart server giữa các đợt thay đổi.
D. Ràng buộc transport với change ticket và phê duyệt nhập PRD.
Đáp án đúng: D

Câu 9: Một bản transport có phần cấu hình vai trò PFCG; khía cạnh nào cần kiểm tra sau khi nhập vào hệ đích?
A. Xác minh role, profile quyền và phép gán user ở client đích.
B. Giả định mọi user đã tự nhận role mới ngay khi import kết thúc.
C. Xác nhận dữ liệu nghiệp vụ của role được chuyển cùng user master.
D. Chỉ mở ST22 và coi không có dump là role đã có hiệu lực.
Đáp án đúng: A

Câu 10: Đội vận hành tạo vai trò mới cho nhân viên kế toán bằng PFCG; hoạt động nào tạo cơ sở phân quyền phù hợp?
A. Thêm toàn bộ transaction vào nhóm Favorites của người dùng.
B. Thiết lập menu, authorization objects rồi sinh profile role.
C. Dùng SM37 để gán quyền trên từng job mà không cần role.
D. Đổi mật khẩu SAP GUI của người dùng thành mật khẩu chung.
Đáp án đúng: B

Câu 11: Người dùng được gán role mới nhưng vẫn không truy cập chức năng như mong đợi; Basis nên kiểm tra gì đầu tiên?
A. Chỉnh trực tiếp mọi bảng quyền trong SAP HANA mà bỏ qua role.
B. Tăng thời gian chờ ở SAP GUI để hệ thống tự cấp quyền còn thiếu.
C. Kiểm tra role, profile và user comparison đã áp dụng ở client.
D. Đổi tên transaction trên menu để loại kiểm tra quyền runtime.
Đáp án đúng: C

Câu 12: Một nhân viên bị từ chối thao tác trong SAP GUI và vừa tái hiện được lỗi; công cụ nào hữu ích để xem kiểm tra quyền thất bại gần nhất?
A. Dùng STMS để xem yêu cầu transport hiện đang chờ được nhập.
B. Dùng ST22 để xem toàn bộ lần kiểm tra quyền của user thành công.
C. Dùng SU53 trong đúng phiên người dùng và đối chiếu quyền thiếu.
D. Dùng SM37 để hiển thị ngay authorization object vừa bị từ chối.
Đáp án đúng: C

Câu 13: Quyền bị từ chối chỉ xuất hiện ngắt quãng trong một luồng nghiệp vụ phức tạp; cách điều tra nào phù hợp?
A. Chỉ dựa vào một ảnh chụp SU53 từ nhiều ngày trước sự cố.
B. Ghi trace quyền có giới hạn bằng STAUTHTRACE trong lúc tái hiện.
C. Gán tạm SAP_ALL cho mọi người dùng rồi giữ quyền này về sau.
D. Chỉ kiểm tra thời gian chạy giao dịch mà bỏ authorization checks.
Đáp án đúng: B

Câu 14: Cùng nhân viên có thể tạo và duyệt chứng từ thanh toán có giá trị lớn; biện pháp phân quyền nào kiểm soát rủi ro này?
A. Gán một role lớn hơn để chứng từ luôn được xử lý đúng hạn.
B. Chỉ yêu cầu người dùng đổi mật khẩu trước khi tự phê duyệt.
C. Rà SoD và tách nhiệm vụ lập, phê duyệt qua các vai trò.
D. Ẩn nút duyệt trong menu nhưng giữ nguyên quyền xử lý nền.
Đáp án đúng: C

Câu 15: Một tài khoản quyền cao được dùng khi xử lý sự cố sản xuất; cơ chế kiểm soát nào phù hợp nhất?
A. Duy trì tài khoản admin dùng chung không lưu dấu vết đăng nhập.
B. Gán toàn bộ quyền cho mọi trực ca để khỏi xin phê duyệt.
C. Cấp quyền khẩn cấp có giới hạn, ghi log và hậu kiểm độc lập.
D. Tắt audit logging trong thời gian xử lý sự cố để giảm tải.
Đáp án đúng: C

Câu 16: Một ứng dụng ngoài dùng RFC truy cập SAP để lấy đơn hàng; cách quản trị tài khoản kỹ thuật nào phù hợp?
A. Cấp quyền RFC tối thiểu, quản lý credential và giám sát truy cập.
B. Dùng tài khoản dialog của trưởng phòng với quyền mọi transaction.
C. Lưu mật khẩu kỹ thuật trực tiếp trong repository của ứng dụng.
D. Cho phép đăng nhập không cần xác thực trên cổng RFC nội bộ.
Đáp án đúng: A

Câu 17: Một tài khoản kết nối trực tiếp SAP HANA cần chỉ đọc một schema báo cáo; cách cấp quyền nào đúng?
A. Gán toàn quyền quản trị database để tránh lỗi truy vấn báo cáo.
B. Dùng database role giới hạn SELECT đúng đối tượng cần thiết.
C. Cấp quyền sửa bảng hệ thống nhằm tối ưu tốc độ đọc báo cáo.
D. Dùng SAP GUI Favorites để giới hạn các bảng được phép đọc.
Đáp án đúng: B

Câu 18: Khi một số dialog work process bị treo trên application server, màn hình quản trị nào phù hợp để kiểm tra?
A. Dùng SU53 để xem tiến trình nào đang tiêu thụ CPU của server.
B. Dùng STMS để đếm toàn bộ work process đang chạy nền.
C. Dùng SM50 tại instance, kết hợp SM66 để xem toàn hệ.
D. Dùng PFCG để mở trạng thái runtime của các work process.
Đáp án đúng: C

Câu 19: Một batch job quan trọng không chạy đúng giờ trong hệ SAP ABAP; nơi nào nên kiểm tra lịch, trạng thái và log job?
A. Dùng SM21 để thay đổi lịch job trực tiếp trong system log.
B. Dùng ST22 để xếp lịch lại tất cả công việc chạy nền.
C. Dùng SM37 để tìm job, trạng thái và thông tin job log.
D. Dùng STMS để hủy mọi job đang chờ trong batch queue.
Đáp án đúng: C

Câu 20: Một giao dịch SAP ABAP kết thúc bằng runtime error; bước điều tra nào tìm thông tin dump liên quan?
A. Mở PFCG, tìm authorization object của mọi role trong hệ.
B. Mở SM37, kiểm tra mọi job hoàn tất trước thời điểm lỗi.
C. Mở STMS, so sánh danh sách request chưa được release.
D. Mở ST22, lọc theo thời điểm và người dùng phát sinh lỗi.
Đáp án đúng: D

Câu 21: Quản trị viên nghi hệ SAP phát sinh lỗi nền ở tầng hệ thống mà ứng dụng không ghi dump; công cụ nào hữu ích?
A. Kiểm tra SM21 và đối chiếu thời điểm sự cố trong system log.
B. Chỉ mở SU53 để xem mọi sự kiện lỗi của hệ thống SAP.
C. Kiểm tra transaction PFCG để tìm mã lỗi trong system log.
D. Chạy user comparison để thu lại toàn bộ log kỹ thuật hệ thống.
Đáp án đúng: A

Câu 22: Người dùng phản ánh giao dịch SAP chậm theo giờ cao điểm; công cụ nào hữu ích để phân tích workload theo thời gian?
A. Dùng ST03N phân tích thời gian đáp ứng và nhóm workload.
B. Dùng STMS để đọc lịch nhập transport thay cho đo phản hồi.
C. Dùng PFCG để tổng hợp phân bổ CPU của từng transaction.
D. Dùng SU53 để suy ra thời gian truy vấn SQL từ lỗi quyền.
Đáp án đúng: A

Câu 23: Tại SAP HANA, bộ nhớ tăng nhanh và câu SQL báo cáo chạy rất chậm; hướng giám sát nào phù hợp?
A. Tăng số role PFCG cấp cho user để giảm thời gian truy vấn.
B. Chỉ xem import queue trong STMS để tìm thời gian chạy SQL.
C. Rà memory, CPU và expensive statements bằng công cụ HANA.
D. Đổi mã client SAP GUI để giải phóng bộ nhớ HANA đang dùng.
Đáp án đúng: C

Câu 24: Hệ thống SAP HANA tăng trưởng dữ liệu nhanh; việc lập kế hoạch dung lượng nên dựa trên cơ sở nào?
A. Chỉ đếm số người dùng SAP GUI có thể mở phiên đăng nhập.
B. Chỉ đo kích thước các file transport được nhập trong tháng.
C. Đo tăng trưởng dữ liệu, sử dụng RAM và ngưỡng tài nguyên thực tế.
D. Ước tính theo dung lượng file Excel do nghiệp vụ gửi hàng tuần.
Đáp án đúng: C

Câu 25: Một nhóm cho rằng HANA savepoint đã đủ thay cho sao lưu dữ liệu; nhận định nào chính xác?
A. Savepoint tự giữ mọi phiên bản lịch sử trên lưu trữ độc lập.
B. Savepoint đồng nghĩa với bản sao dự phòng offsite đã kiểm thử.
C. Savepoint tự bảo đảm phục hồi mọi sự cố vật lý của lưu trữ.
D. Savepoint hỗ trợ bền vững dữ liệu nhưng không thay data backup.
Đáp án đúng: D

Câu 26: Doanh nghiệp muốn phục hồi SAP HANA tới mốc thời gian trước khi nhập dữ liệu lỗi; điều kiện nào quan trọng?
A. Chỉ cần snapshot giao diện SAP GUI của ngày trước khi nhập.
B. Cần data backup và log backup đủ cho thời điểm phục hồi.
C. Chỉ cần export danh sách transaction code đã chạy trong ngày.
D. Chỉ cần bật thêm một application server cho hệ thống SAP ABAP.
Đáp án đúng: B

Câu 27: Sổ tay vận hành SAP HANA ghi backup thành công nhưng chưa từng thử phục hồi; cách chứng minh khả năng DR nào phù hợp?
A. Chỉ đối chiếu kích thước file backup với lần chạy của tuần trước.
B. Chỉ xem log backup ở trạng thái xanh trong công cụ giám sát.
C. Chỉ xác nhận lịch backup đang chạy trên hệ production hằng đêm.
D. Thử restore trên hệ phù hợp rồi đo RPO, RTO và tính toàn vẹn.
Đáp án đúng: D

Câu 28: Một doanh nghiệp cần giảm thời gian gián đoạn khi node HANA chính gặp sự cố; cơ chế nào hướng tới tính sẵn sàng cao?
A. Chỉ tăng số lượng SAP GUI shortcut trên máy nhân viên dùng.
B. Chỉ chạy thêm job export dữ liệu nghiệp vụ vào cuối mỗi ngày.
C. Cấu hình HANA System Replication và failover đã thử nghiệm.
D. Chỉ nhân bản các transport request trong hệ thống DEV.
Đáp án đúng: C

Câu 29: Đội Basis cho rằng System Replication đồng nghĩa không cần backup HANA; phản biện chính xác nhất là gì?
A. Replication có thể sao lỗi dữ liệu; backup vẫn cần khôi phục.
B. Replication luôn giữ mọi lịch sử dữ liệu bị xóa mà không cần bản sao.
C. Replication tự thay thế các phép thử phục hồi và lưu trữ offsite.
D. Replication làm mọi log backup không còn tác dụng với hệ thống.
Đáp án đúng: A

Câu 30: Một hệ SAP HANA có cụm dự phòng nhưng chưa rõ ai quyết định failover; bước chuẩn bị quan trọng là gì?
A. Quy định tiêu chí kích hoạt, người chịu trách nhiệm và diễn tập.
B. Cho bất kỳ người dùng SAP GUI khởi động failover nếu thấy chậm.
C. Xem failover chỉ là thao tác phần cứng, không cần quy trình.
D. Chờ sự cố sản xuất đầu tiên rồi tự xác định chủ hệ thống.
Đáp án đúng: A

Câu 31: Trước kỳ nâng cấp SAP S/4HANA, đội Basis muốn rà tương thích và các bước kỹ thuật cần thiết; hướng chuẩn bị nào phù hợp?
A. Chỉ nâng bản SAP GUI trên laptop của toàn bộ nhân viên.
B. Chỉ thay đổi company code của từng đơn vị để thử chức năng.
C. Chỉ import lại role PFCG mà bỏ qua tương thích phần mềm.
D. Dùng Maintenance Planner và kế hoạch nâng cấp có kiểm chứng.
Đáp án đúng: D

Câu 32: Doanh nghiệp cân nhắc chuyển SAP ERP/ECC lên SAP S/4HANA; phân tích nào giúp nhận diện vấn đề chuyển đổi sớm?
A. Chỉ kiểm tra số lượng shortcut giao dịch trên desktop user.
B. Rà Readiness Check, simplification items và phụ thuộc hệ thống.
C. Chỉ so dung lượng thư mục export của bộ phận kế toán cũ.
D. Chỉ hỏi vendor về màu giao diện SAP Fiori sau khi chuyển.
Đáp án đúng: B

Câu 33: Một hệ SAP có nhiều chương trình Z tùy biến trước chuyển đổi S/4HANA; hoạt động nào giảm rủi ro tương thích?
A. Dùng ABAP Test Cockpit rà custom code và sửa lỗi tương thích.
B. Giữ nguyên mọi truy vấn trực tiếp vào cấu trúc dữ liệu cũ.
C. Chỉ nâng cấp font và giao diện của các báo cáo Z hiện có.
D. Chỉ tăng máy chủ ứng dụng mà không kiểm tra mã ABAP.
Đáp án đúng: A

Câu 34: Trong chuyển đổi sang SAP S/4HANA, dữ liệu khách hàng và nhà cung cấp có thay đổi mô hình quản trị; nội dung nào cần chuẩn bị?
A. Giữ hai loại đối tượng hoàn toàn tách biệt mà không cần mapping.
B. Kiểm tra Business Partner và quy tắc chuyển dữ liệu liên quan.
C. Chỉ đổi mật khẩu người dùng FI để kích hoạt mô hình mới.
D. Chỉ chuyển dữ liệu master sang Excel và không kiểm tra cấu trúc.
Đáp án đúng: B

Câu 35: Theo SAP Activate, hoạt động fit-to-standard với người dùng chủ chốt thường gắn với pha nào?
A. Discover, để hoàn tất tất cả unit test của môi trường PRD.
B. Deploy, để định nghĩa mới toàn bộ yêu cầu chưa từng khảo sát.
C. Run, để thay thế quy trình kiểm thử tích hợp trước go-live.
D. Explore để làm fit-to-standard và xác định chênh lệch nghiệp vụ.
Đáp án đúng: D

Câu 36: Trong SAP Activate, pha Realize nên tập trung vào mục tiêu nào của nhóm triển khai?
A. Chỉ quyết định sản phẩm có nên đầu tư hay không từ đầu.
B. Chỉ thực hiện hoạt động chăm sóc vận hành sau khi ổn định.
C. Cấu hình, xây dựng phần cần thiết và kiểm thử giải pháp đã chốt.
D. Chỉ khóa hệ thống nguồn và mở hệ mới trong giờ cutover.
Đáp án đúng: C

Câu 37: Đội chuyển đổi S/4HANA chuẩn bị go-live nhưng chưa chạy thử trình tự khóa hệ cũ và đối soát dữ liệu; việc nào cần ưu tiên?
A. Diễn tập cutover runbook, điểm kiểm soát và phương án quay lại.
B. Chỉ điều chỉnh quyền menu cho người dùng cuối trong hệ mới.
C. Chỉ tổng hợp tiến độ đào tạo mà chưa thử chuyển dữ liệu thực.
D. Chỉ tăng số lần họp báo cáo tình trạng trước ngày go-live.
Đáp án đúng: A

Câu 38: Dự án triển khai S/4HANA mới cần nạp master và số dư mở từ hệ nguồn; cách nào phù hợp để kiểm tra dữ liệu?
A. Chỉ sao chép cơ sở dữ liệu ERP cũ lên HANA rồi mở PRD.
B. Chỉ nhập vài bản ghi thử bằng tay và bỏ yêu cầu số dư.
C. Chỉ để hệ thống đích tự điền mọi giá trị thiếu khi import.
D. Dùng S/4HANA Migration Cockpit và đối soát kết quả nghiệp vụ.
Đáp án đúng: D

Câu 39: Đến giờ go-live, đối soát số dư kho chưa đạt dù hệ SAP S/4HANA vận hành kỹ thuật ổn; quyết định nào phù hợp?
A. Cho chạy chính thức vì tất cả instance SAP đều đã khởi động.
B. Chỉ kiểm tra số role người dùng đã sinh đủ trên hệ đích.
C. Chỉ so thời gian đăng nhập SAP Fiori với thời gian ERP cũ.
D. Dựa vào tiêu chí go/no-go và phê duyệt rủi ro kinh doanh.
Đáp án đúng: D

Câu 40: Sau go-live S/4HANA, ticket từ nhiều phòng ban trùng lặp và không ai nhận xử lý lỗi Basis; mô hình hỗ trợ nào phù hợp?
A. Chuyển mọi phản ánh thẳng cho vendor nhưng không cần phân loại.
B. Lập hypercare có ticket chung, owner, SLA và lộ trình bàn giao.
C. Để từng bộ phận tự tạo quy tắc vận hành riêng trên hệ PRD.
D. Đợi đến kỳ bảo trì sau để gom tất cả yêu cầu từ người dùng.
Đáp án đúng: B
