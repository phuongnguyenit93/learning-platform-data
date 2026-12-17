Khi một doanh nghiệp có ba môi trường SAP phát triển, kiểm thử và production, bạn sẽ thiết kế landscape, luồng thay đổi và ranh giới dữ liệu để tránh thử nghiệm ảnh hưởng giao dịch thật như thế nào?
Một hệ thống SAP ERP nhiều application server thỉnh thoảng mất kết nối khi một node bị quá tải, bạn sẽ giải thích vai trò của message server, load balancing và instance profile để xác định điểm nghẽn như thế nào?
Một instance SAP không khởi động được sau bảo trì hệ điều hành nhưng database HANA vẫn hoạt động, bạn sẽ kiểm tra thứ tự khởi động, dịch vụ trung tâm, log và trạng thái process ở từng tầng ra sao?
Khi một người dùng báo giao dịch SAP GUI chậm còn đồng nghiệp mở Fiori vẫn nhanh, bạn sẽ lập quy trình phân biệt client, network, application server, database và đường đi request như thế nào?
Một hệ thống có nhiều SAP clients trong cùng một SID, bạn sẽ giải thích dữ liệu client-dependent và client-independent khác nhau thế nào khi lập kế hoạch thử nghiệm và transport?
Khi nhóm Basis phải tạo client mới để kiểm thử tích hợp, bạn sẽ xác định dữ liệu được sao chép, quyền truy cập, dung lượng và việc che dữ liệu cá nhân trước khi tạo ra sao?
Một đợt client copy thất bại ở giữa và để dữ liệu chưa đồng nhất, bạn sẽ kiểm tra log, điều kiện phục hồi và tiêu chí cho phép sử dụng client sau khi chạy lại như thế nào?
Một hệ thống SAP có application server, ASCS và HANA đặt trên các máy khác nhau, bạn sẽ giải thích vai trò từng thành phần và cách xác định failure domain của từng máy như thế nào?
Khi enqueue lock service ngừng hoạt động trong giờ cao điểm, người dùng không thể cập nhật một số chứng từ dù ứng dụng vẫn mở, bạn sẽ phân tích cách phát hiện và kế hoạch phục hồi tính nhất quán khóa ra sao?
Một ứng dụng SAP sử dụng dialog, background và update work processes nhưng tỷ lệ giao dịch treo tăng sau khi chạy job định kỳ, bạn sẽ đánh giá phân bổ work process và lịch tải như thế nào?
Khi một work process bị giữ quá lâu bởi giao dịch báo cáo, bạn sẽ xác định liệu đang chờ DB, RFC, enqueue lock hay xử lý ABAP bằng công cụ giám sát nào và tránh hủy giao dịch sai ra sao?
Một đợt mở rộng application server làm số instance tăng nhưng người dùng vẫn bị tập trung trên một node, bạn sẽ điều tra logon groups, message server và cấu hình phân phối tải như thế nào?
Một hệ thống dùng SAP GUI và ứng dụng Fiori cho cùng quy trình mua hàng, bạn sẽ mô tả các lớp frontend, Gateway, backend và xác định nơi kiểm tra lỗi theo triệu chứng khác nhau ra sao?
Khi một tile Fiori hiển thị nhưng không tải được dữ liệu OData cho người dùng mới, bạn sẽ phân biệt cấu hình dịch vụ, vai trò ứng dụng, authorization backend và lỗi browser như thế nào?
Một hệ thống cần cho phép ứng dụng bên ngoài gọi dịch vụ SAP qua RFC hoặc HTTP, bạn sẽ xác định các endpoint, user type, giới hạn quyền và chính sách quan sát trước khi mở kết nối ra sao?
Khi kết nối RFC từ hệ thống tích hợp tới SAP đột ngột thất bại sau khi đổi mật khẩu tài khoản kỹ thuật, bạn sẽ điều tra destination, thông tin xác thực, chính sách khóa tài khoản và retry như thế nào?
Một doanh nghiệp có nhiều hệ thống SAP phát sinh bản ghi tRFC hoặc qRFC tồn đọng, bạn sẽ kiểm tra thứ tự xử lý, trạng thái queue và nguy cơ chạy lại trùng giao dịch ra sao?
Khi nhiều người dùng cùng sửa một đối tượng kinh doanh và gặp thông báo đang bị khóa, bạn sẽ phân biệt enqueue application lock với database lock và điều kiện giải phóng khóa an toàn như thế nào?
Một màn hình báo lỗi cập nhật chứng từ nhưng số liệu giao dịch đã xuất hiện một phần, bạn sẽ điều tra update task, commit logic và thông tin lỗi để tránh sửa trực tiếp dữ liệu như thế nào?
Khi một batch job báo hoàn thành thành công nhưng file output không được tạo, bạn sẽ kiểm tra job steps, spool, quyền thư mục, external commands và điều kiện đánh dấu thành công ra sao?
Một job nền chạy ổn vào ban đêm nhưng bị hủy khi lịch đóng sổ thay đổi, bạn sẽ thiết kế phụ thuộc job, thời gian chờ và cách phát hiện xung đột nguồn lực như thế nào?
Khi người dùng báo không in được chứng từ dù giao dịch lưu thành công, bạn sẽ phân biệt lỗi spool request, output device, host spooler và network printer như thế nào?
Một tổ chức chuyển từ máy in văn phòng sang dịch vụ in tập trung, bạn sẽ xây checklist mapping output device, authorization, font tiếng Việt và kiểm thử trước khi đưa vào production ra sao?
Khi SAP filesystem gần đầy do trace, spool và interface files tăng nhanh, bạn sẽ phân loại dữ liệu có thể dọn, retention bắt buộc và quy trình giải phóng dung lượng không phá log kiểm toán như thế nào?
Một hệ thống có nhiều interface file trao đổi dữ liệu với đối tác, nhưng file cũ không được dọn và file mới đôi khi bị xử lý hai lần, bạn sẽ thiết kế giám sát, chính sách lưu trữ và quy tắc idempotency như thế nào?
Khi CPU application server tăng đột biến nhưng HANA CPU vẫn bình thường, bạn sẽ thu thập các chỉ số, đối chiếu workload và xác định lớp xử lý gây tải như thế nào?
Một hệ thống mới triển khai có thời gian phản hồi chậm ở lần mở giao dịch đầu tiên nhưng nhanh ở các lần sau, bạn sẽ phân biệt initialization, compilation, buffering và cache effects như thế nào?
Khi một thay đổi tham số instance profile có thể cải thiện throughput nhưng tăng sử dụng RAM, bạn sẽ lập baseline, thử nghiệm trên QA và kế hoạch rollback trước khi áp dụng ra sao?
Một môi trường SAP được sao chép từ production để thử upgrade, bạn sẽ kiểm tra system identity, destinations, email, job schedule và nguy cơ gọi nhầm dịch vụ production sau copy như thế nào?
Sau một system refresh từ production sang QA, một số interface vô tình gửi chứng từ ra hệ thống ngoài, bạn sẽ thiết kế quy trình khóa kết nối và kiểm thử hệ thống hậu refresh như thế nào?
Một công ty vận hành SAP trên cloud IaaS nhưng vẫn giữ trách nhiệm Basis, bạn sẽ phân định trách nhiệm OS, database, application, backup và network với nhà cung cấp hạ tầng như thế nào?
Một yêu cầu nâng phiên bản kernel SAP đến từ bản vá bảo mật, bạn sẽ xác định compatibility, downtime window, rollback và bộ smoke test theo chức năng thiết yếu như thế nào?
Khi user phản ánh màn hình SAP chậm chỉ tại một chi nhánh, bạn sẽ so sánh latency WAN, DNS, TLS, endpoint security và máy trạm trước khi tăng cấu hình server như thế nào?
Một tổ chức có nhiều time zone làm job chạy khác giờ kỳ vọng sau khi đổi DST ở nước ngoài, bạn sẽ xác định quy tắc thời gian hệ thống, lịch batch và giao tiếp với business owners ra sao?
Khi SAP application server cần đồng bộ thời gian với HANA và các hệ thống tích hợp, bạn sẽ phân tích tác động của clock skew lên log correlation, authentication và thứ tự chứng từ như thế nào?
Một hệ thống SAP chạy liên tục cho dây chuyền sản xuất và không có cửa sổ dừng thông thường, bạn sẽ thiết kế lịch bảo trì, đánh giá mức khả dụng và phương án giảm tác động tới giao dịch đang chạy như thế nào?
Một transport request từ DEV đi qua QA nhưng khi import vào production gây sai màn hình do thiếu dependency, bạn sẽ thiết kế kiểm tra trình tự import, phụ thuộc package và tiêu chí phê duyệt release như thế nào?
Khi một cấu hình customizing được thay đổi trực tiếp trong production để xử lý sự cố gấp, bạn sẽ đánh giá rủi ro lệch cấu hình giữa các môi trường và quy trình đồng bộ trở lại DEV/QA ra sao?
Một nhóm có nhiều transport cùng sửa một đối tượng ABAP hoặc cấu hình chung và không biết thứ tự import nào an toàn, bạn sẽ xây ma trận phụ thuộc, ownership và kiểm thử regression như thế nào?
Trong hệ thống vận hành có Workbench và Customizing transports, bạn sẽ phân biệt phạm vi đối tượng, tính client-dependent và cách quản lý luồng chuyển môi trường cho từng loại như thế nào?
Một transport được import báo trạng thái lỗi nhưng một số đối tượng đã được áp dụng, bạn sẽ xác định trạng thái thật, khả năng phục hồi và vì sao không thể coi rollback là tự động hoàn toàn như thế nào?
Khi đội QA yêu cầu chặn mọi transport thiếu bằng chứng kiểm thử vào production, bạn sẽ thiết kế cổng phê duyệt có liên kết change request, kết quả test và điều kiện ngoại lệ khẩn cấp ra sao?
Một doanh nghiệp thay đổi vai trò người dùng bằng transport PFCG giữa hai hệ thống nhưng quyền sinh ra khác nhau sau import, bạn sẽ kiểm tra profile generation, user assignment và cấu hình liên quan như thế nào?
Một dự án S/4HANA có nhiều nhánh phát triển kéo dài qua các đợt phát hành, bạn sẽ xây transport landscape và quản lý retrofit để sửa lỗi production không bị mất trong nhánh triển khai như thế nào?
Khi một transport chỉ được kiểm tra trên dữ liệu QA quá nhỏ, production phát sinh timeout sau import, bạn sẽ thiết kế thử nghiệm khối lượng, kế hoạch rollback chức năng và giám sát hậu triển khai như thế nào?
Một batch transport gồm vài chục request nhưng một request giữa chuỗi lỗi, bạn sẽ xác định nên dừng hay tiếp tục dựa trên dependency và tính nhất quán dữ liệu như thế nào?
Một đội SAP muốn tự động triển khai transport trong pipeline CI/CD nhưng vẫn yêu cầu duyệt thủ công ở production, bạn sẽ phân định kiểm tra tự động, segregation of duties và audit log ra sao?
Khi môi trường QA vừa được refresh từ production và mất các transport chưa được nhập vào production, bạn sẽ thiết kế quy trình ghi nhận, khôi phục danh sách thay đổi và xác minh trạng thái phát triển ra sao?
Một kế hoạch bảo trì gồm nâng kernel, bản vá SAP component và cập nhật HANA, bạn sẽ lập thứ tự công việc, kiểm tra phụ thuộc phiên bản và tiêu chí quay lui như thế nào?
Khi SAP Note yêu cầu điều kiện tiên quyết hoặc chứa sửa đổi thủ công, bạn sẽ xác định ảnh hưởng lên custom code và bộ kiểm thử trước khi triển khai như thế nào?
Một hệ thống cần thay đổi profile parameter nhưng không rõ tham số nào cần restart mới có hiệu lực, bạn sẽ tra cứu thuộc tính tham số và thiết kế thử nghiệm thay đổi như thế nào?
Một bản vá bảo mật phải áp dụng gấp trong mùa đóng sổ, bạn sẽ cân bằng rủi ro khai thác, downtime dự kiến, kiểm tra tương thích và phương án giảm thiểu tạm thời ra sao?
Một ứng dụng SAP báo nhiều short dump sau đợt nâng cấp nhưng chỉ xảy ra ở một giao dịch cụ thể, bạn sẽ dùng thông tin dump, workload và transport history để khoanh vùng nguyên nhân thế nào?
Một người dùng nhận thông báo update termination nhưng báo cáo giám sát hệ thống chỉ hiển thị màu xanh, bạn sẽ đối chiếu dấu hiệu từ update requests, hệ thống log và tác động nghiệp vụ như thế nào?
Khi nhiều batch jobs chuyển sang trạng thái delay vào giờ cao điểm, bạn sẽ phân tích background work processes, lịch job, external dependency và ưu tiên nghiệp vụ ra sao?
Một dashboard vận hành SAP có CPU và memory bình thường nhưng người dùng báo giao dịch chậm, bạn sẽ bổ sung response time, DB time, wait time và business transaction metrics như thế nào?
Một sự cố SAP xảy ra theo chu kỳ vào mỗi cuối tháng, bạn sẽ tương quan log, job schedule, database workload và lịch khóa sổ để xây giả thuyết kiểm chứng ra sao?
Một instance thường xuyên hết dialog work processes khi người dùng chạy một báo cáo nặng, bạn sẽ lựa chọn điều chỉnh workload, workload class hay tối ưu ứng dụng dựa trên dữ liệu như thế nào?
Khi một phiên SAP bị treo vì khóa tồn tại lâu sau khi người dùng đã mất kết nối, bạn sẽ xác minh ownership, giao dịch đang chờ và rủi ro xóa lock thủ công như thế nào?
Một hệ thống có log tăng lỗi giao tiếp với message server sau thay đổi firewall, bạn sẽ thiết kế quy trình kiểm tra cổng kết nối, DNS, certificate và trạng thái dịch vụ như thế nào?
Khi một chương trình xử lý giao diện có tỉ lệ lỗi tăng nhưng không ghi correlation ID, bạn sẽ thiết kế cách nối log từ SAP, middleware và hệ thống đối tác để truy dấu giao dịch như thế nào?
Một đội vận hành nhận quá nhiều cảnh báo lặp từ cùng một sự cố HANA làm mất tín hiệu quan trọng, bạn sẽ thiết kế cơ chế deduplication, severity và escalation theo tác động nghiệp vụ như thế nào?
Khi SAP Solution Manager hoặc nền tảng giám sát khác bị gián đoạn, bạn sẽ xác định các phép kiểm tra trực tiếp tối thiểu để duy trì khả năng phát hiện sự cố nghiêm trọng như thế nào?
Một lỗi performance chỉ xảy ra sau khi số liệu tăng mạnh vào cuối quý, bạn sẽ lập baseline theo thời gian, phân loại giao dịch và đo trước/sau tuning như thế nào?
Một hệ thống có giao dịch bị timeout nhưng không có short dump tương ứng, bạn sẽ phân tích timeout tại browser, reverse proxy, Gateway, application server và database như thế nào?
Khi một người dùng báo không truy cập được SAP Fiori từ ngoài công ty trong khi mạng nội bộ vẫn bình thường, bạn sẽ kiểm tra access path, reverse proxy, identity provider và certificate như thế nào?
Một tổ chức muốn bảo trì nhiều ứng dụng SAP theo cùng lịch nhưng mỗi hệ thống có SLA khác nhau, bạn sẽ xây bản đồ phụ thuộc nghiệp vụ và kế hoạch cửa sổ dừng riêng như thế nào?
Một incident sản xuất gây gián đoạn nhiều chi nhánh, bạn sẽ phân biệt vai trò incident commander, Basis, HANA DBA, networking và business owner trong quá trình điều phối như thế nào?
Khi sự cố đã được khôi phục nhưng nguyên nhân gốc chưa rõ, bạn sẽ thiết kế post-incident review, timeline, evidence retention và hành động phòng ngừa có thể kiểm chứng như thế nào?
Một đội vận hành chỉ lưu metric trung bình theo giờ nên bỏ sót latency tăng đột biến vài phút, bạn sẽ đề xuất cách thu thập percentiles, event correlation và giữ dữ liệu quan sát như thế nào?
Khi một ứng dụng quan trọng có lịch batch liên kết với ERP, middleware và warehouse, bạn sẽ thiết kế runbook nhận biết lỗi từng bước và kiểm tra dữ liệu đã được ghi một phần ra sao?
Một tổ chức dùng dashboard health check một màu xanh cho toàn SAP nhưng một số API bên ngoài không hoạt động, bạn sẽ xác định chỉ số liveness, readiness và kiểm thử giao dịch đầu cuối như thế nào?
Một nhân viên được giao thêm vai trò SAP nhưng vẫn nhận lỗi không có quyền khi mở giao dịch kế toán, bạn sẽ dùng thông tin authorization check, role assignment và user comparison để chẩn đoán như thế nào?
Một team đề xuất thêm quyền SAP_ALL cho tất cả tài khoản support để giảm ticket, bạn sẽ phân tích nguy cơ và thiết kế mô hình least privilege cùng quy trình cấp quyền khẩn cấp như thế nào?
Khi xây role PFCG cho nhân viên mua hàng ở hai plant khác nhau, bạn sẽ phân biệt chức năng giao dịch với organizational levels và kiểm thử quyền đúng phạm vi như thế nào?
Một người dùng có thể xem danh sách chứng từ thuộc tất cả company code dù chỉ được giao một chi nhánh, bạn sẽ truy dấu authorization objects và bộ lọc dữ liệu của ứng dụng như thế nào?
Khi lỗi authorization chỉ xảy ra trong một bước nền của workflow mà không xảy ra khi người dùng thao tác trực tiếp, bạn sẽ xác định user context và quyền chạy job như thế nào?
Một bộ phận yêu cầu cấp vai trò mới trên SAP GUI và tile tương ứng trên Fiori, bạn sẽ kiểm tra role backend, business catalogs, spaces/pages và khả năng truy cập dịch vụ như thế nào?
Một ứng dụng Fiori vẫn mở được tile nhưng OData trả lỗi 403 cho một số người dùng, bạn sẽ phân biệt UI assignment với authorization của dịch vụ và dữ liệu backend ra sao?
Khi nhiều composite roles chứa cùng quyền nhạy cảm khó truy vết, bạn sẽ tổ chức phân tích role inheritance, quyền thực nhận và kế hoạch giảm trùng lặp như thế nào?
Một nhân viên chuyển từ phòng tài chính sang kho nhưng quyền cũ vẫn còn hoạt động, bạn sẽ thiết kế joiner-mover-leaver workflow và kiểm tra quyền tồn dư như thế nào?
Một tài khoản kỹ thuật dùng cho RFC đã được cấu hình như dialog user và mật khẩu không đổi nhiều năm, bạn sẽ đánh giá loại tài khoản, credential rotation và đặc quyền cần thiết như thế nào?
Một integration user bị khóa sau nhiều lần đăng nhập lỗi khiến các đơn hàng không đồng bộ, bạn sẽ xác định nguyên nhân xác thực, quản lý secrets và cơ chế chống retry vô hạn như thế nào?
Khi nhân viên nghỉ việc nhưng còn sở hữu batch job production, bạn sẽ tìm phụ thuộc user, chuyển ownership và bảo đảm các job thiết yếu không ngừng hoạt động như thế nào?
Một doanh nghiệp cần kiểm soát phân tách nhiệm vụ khi cùng người có quyền tạo vendor và duyệt thanh toán, bạn sẽ thiết kế quy tắc SoD, chứng cứ kiểm tra và xử lý ngoại lệ như thế nào?
Một người dùng được cấp quyền khẩn cấp để sửa dữ liệu cuối kỳ, bạn sẽ thiết kế thời hạn truy cập, phê duyệt, log hành động và review sau phiên emergency access ra sao?
Khi role authorization thay đổi nhưng người dùng vẫn giữ session cũ, bạn sẽ xác minh thời điểm quyền có hiệu lực, user buffer và nhu cầu đăng nhập lại an toàn như thế nào?
Một đội dự án muốn kiểm tra role theo tên transaction có thể chạy nhưng không kiểm tra dữ liệu được xem, bạn sẽ thiết kế test cases theo authorization object và phạm vi organizational data ra sao?
Một báo cáo xuất dữ liệu khách hàng từ SAP cho đối tác ngoài công ty, bạn sẽ kiểm tra quyền export, phân loại dữ liệu, masking và dấu vết truy cập sau xuất như thế nào?
Khi dùng SSO giữa identity provider và SAP Fiori, việc đổi chứng chỉ ký làm tất cả user bị từ chối login, bạn sẽ kiểm tra trust relationship, clock skew và kế hoạch quay lại cấu hình cũ như thế nào?
Một hệ thống yêu cầu MFA cho truy cập từ mạng ngoài nhưng không muốn phá luồng tích hợp dùng service user, bạn sẽ phân biệt kênh human login và machine authentication như thế nào?
Một tổ chức hợp nhất nhiều hệ thống SAP và có các user ID giống nhau nhưng thuộc các nhân sự khác nhau, bạn sẽ xây quy tắc identity mapping và tránh cấp nhầm quyền ra sao?
Khi một audit phát hiện nhiều quyền rộng tồn tại qua các dự án đã kết thúc, bạn sẽ xây chiến dịch recertification theo owner, tần suất và bằng chứng phê duyệt như thế nào?
Một developer cần debug lỗi production và yêu cầu truy cập dữ liệu nhạy cảm trực tiếp, bạn sẽ thiết kế phương án log đã ẩn thông tin, session có giám sát và phê duyệt theo rủi ro như thế nào?
Khi một thay đổi role từ DEV được transport sang production nhưng user assignment không nằm trong cùng quy trình, bạn sẽ xác định cách đồng bộ profile và cấp quyền thực nhận như thế nào?
Một tổ chức có nhiều authorization objects tùy chỉnh cho Z transaction, bạn sẽ thiết kế quy tắc kiểm tra trong mã và test để tránh cấp quyền giao dịch mà bỏ lọt quyền dữ liệu như thế nào?
Một HANA database user được cấp quyền đọc toàn schema chỉ để chạy một báo cáo, bạn sẽ phân tích rủi ro và thiết kế role hoặc đối tượng truy cập hẹp hơn như thế nào?
Một người dùng có quyền ở tầng SAC nhưng không có quyền tại HANA hoặc CDS nguồn, khiến kết quả báo cáo rỗng; bạn sẽ chẩn đoán chuỗi authorization từ consumer tới source như thế nào?
Một ứng dụng external dùng destination SAP với mật khẩu hardcoded trong file cấu hình, bạn sẽ thiết kế chuyển sang kho secrets, mã hóa đường truyền và rotation không gián đoạn ra sao?
Một tổ chức nhận thấy log quản trị SAP có chứa token và thông tin cá nhân, bạn sẽ phân loại trường cần redaction và chính sách lưu giữ để phục vụ kiểm toán mà không mở rộng rò rỉ như thế nào?
Khi HANA audit log ghi nhận các truy vấn bất thường vào bảng nhạy cảm ngoài giờ hành chính, bạn sẽ xác định bước điều tra và cách bảo toàn bằng chứng như thế nào?
Một yêu cầu cấp quyền mới gây mâu thuẫn SoD nhưng có lý do vận hành hợp lệ, bạn sẽ đánh giá compensating controls, expiry và quy trình chấp nhận rủi ro như thế nào?
Một hệ thống có quyền administrator được chia sẻ bởi nhiều người trong ca trực, bạn sẽ thiết kế tài khoản định danh cá nhân, truy cập được quản lý và khả năng quy trách nhiệm như thế nào?
Khi kết nối giữa SAP và HANA chuyển sang TLS nhưng một server vẫn chấp nhận certificate đã hết hạn, bạn sẽ kiểm tra cấu hình trust, certificate lifecycle và chính sách bắt buộc mã hóa như thế nào?
Một doanh nghiệp có nhiều nguồn identity và người dùng bị khóa ở một nơi nhưng vẫn đăng nhập được hệ thống khác, bạn sẽ thiết kế quy tắc đồng bộ trạng thái, deprovisioning và kiểm tra lỗ hổng ra sao?
Khi có sự cố tài khoản SAP bị nghi chiếm quyền kiểm soát, bạn sẽ ưu tiên cô lập phiên, bảo vệ log, kiểm tra hoạt động bất thường và quy trình phục hồi truy cập như thế nào?
Một nhà cung cấp được cấp quyền truy cập SAP để bảo trì định kỳ nhưng hợp đồng chỉ cho phép các khung giờ xác định, bạn sẽ triển khai kiểm soát điều kiện truy cập và theo dõi hoạt động như thế nào?
Khi quy định bảo mật thay đổi yêu cầu phân loại dữ liệu trên mọi report SAP, bạn sẽ lập inventory đối tượng phân tích, owner và quy trình chứng nhận lại quyền truy cập như thế nào?
Một SAP HANA database có mức sử dụng bộ nhớ tăng đều sau nhiều đợt load dữ liệu, bạn sẽ phân biệt memory allocation, memory limit, cache và tình trạng thực sự thiếu tài nguyên như thế nào?
Khi một truy vấn HANA rất chậm nhưng CPU toàn hệ thống trung bình thấp, bạn sẽ kiểm tra expensive statements, execution plan, wait time và giới hạn concurrency theo thứ tự nào?
Một hệ thống báo lỗi không đủ bộ nhớ khi chạy báo cáo lớn trong HANA, bạn sẽ xác định statement memory, cấp phát theo tenant và các phép join gây bùng nổ dữ liệu như thế nào?
Một bảng HANA tăng kích thước lớn sau khi tải dữ liệu định kỳ, bạn sẽ xác định tác động của column store, delta storage và quy trình merge đối với hiệu năng truy vấn như thế nào?
Khi một workload ghi thay đổi dữ liệu liên tục và query thời gian thực chậm dần, bạn sẽ kiểm tra delta merge, savepoints và các chỉ số ghi/đọc HANA như thế nào?
Một mô hình HANA có nhiều joins nhưng hàng triệu dòng bị nhân bản vì cardinality không đúng, bạn sẽ dùng explain plan và phép đối chiếu row count để tìm nguyên nhân như thế nào?
Một dashboard báo cáo trễ do một calculation view phức tạp, bạn sẽ phân tích pruning, filter pushdown, partitioning và độ chọn lọc của predicate trước khi tăng cấu hình máy như thế nào?
Một SAP HANA tenant trên hệ thống multi-database container hết dung lượng nhưng các tenant khác vẫn bình thường, bạn sẽ khoanh vùng filesystem, memory, persistence và giới hạn tài nguyên ra sao?
Khi data volume của HANA gần đầy trong khi log volume còn nhiều chỗ, bạn sẽ phân biệt nguyên nhân tăng kích thước, mức cảnh báo và hành động không làm hỏng khả năng khôi phục như thế nào?
Một HANA log volume đầy khiến nhiều giao dịch bị chặn, bạn sẽ xác định trạng thái log backup, lỗi destination và nguy cơ xóa log files thủ công như thế nào?
Một doanh nghiệp muốn đặt recovery point objective năm phút cho HANA nhưng chỉ có full backup hàng đêm, bạn sẽ phân tích yêu cầu log backup, backup chain và phép đo RPO thực tế như thế nào?
Khi backup HANA được hệ thống đánh dấu thành công nhưng bản sao ở kho lưu trữ từ xa bị thiếu, bạn sẽ thiết kế kiểm thử khôi phục và đối chiếu backup catalog với artifact như thế nào?
Một kế hoạch sao lưu gồm full backup, differential hoặc incremental và log backup, bạn sẽ xác định phụ thuộc các bản backup để phục hồi đến thời điểm cụ thể như thế nào?
Khi HANA cần khôi phục tới trước thời điểm nhập nhầm một lô dữ liệu, bạn sẽ xác định mốc timestamp, trạng thái backup chain và rủi ro mất giao dịch hợp lệ gần mốc đó như thế nào?
Một tổ chức định kỳ kiểm thử restore HANA nhưng chỉ xác nhận database start thành công, bạn sẽ thêm các bước application consistency và đối chiếu business transaction nào để chứng minh khôi phục hữu dụng ra sao?
Khi cần phục hồi SAP trên một site khác với hostname và network khác, bạn sẽ xác định ảnh hưởng của system identity, certificate, destinations và các thành phần application như thế nào?
Một HANA system replication setup có secondary liên tục tụt phía sau primary vào giờ cao điểm, bạn sẽ phân tích network throughput, log replay, chế độ replication và khả năng đáp ứng RPO như thế nào?
Khi HANA primary ngừng hoạt động và đội vận hành cân nhắc takeover sang secondary, bạn sẽ xác định các điều kiện xác nhận trạng thái đồng bộ, split-brain risk và vai trò của cluster fencing như thế nào?
Một failover HANA thành công ở tầng database nhưng ứng dụng SAP vẫn không kết nối lại được, bạn sẽ kiểm tra virtual hostname, client routing, credentials và tính sẵn sàng của các service phụ trợ như thế nào?
Khi có nguy cơ mất cả primary và secondary HANA trong cùng trung tâm dữ liệu, bạn sẽ thiết kế DR site độc lập, bản sao backup và diễn tập phục hồi xuyên vùng như thế nào?
Một doanh nghiệp yêu cầu RTO dưới hai giờ nhưng restore test mất hơn sáu giờ, bạn sẽ lập phân tích chênh lệch theo backup size, băng thông, thủ tục ứng dụng và nhân sự như thế nào?
Khi một hệ thống HANA có backup hằng ngày nhưng chưa có phương án kiểm tra checksum hoặc khả năng đọc thực tế, bạn sẽ bổ sung verification và diễn tập nào để phát hiện backup không dùng được như thế nào?
Một job housekeeping trên HANA được chạy theo lịch nhưng ngay sau đó truy vấn reporting chậm bất thường, bạn sẽ đánh giá tác động tác vụ nền, resource contention và lịch bảo trì phù hợp như thế nào?
Khi một bộ phận đề nghị tăng memory limit HANA để tránh lỗi mà không phân tích query đỉnh tải, bạn sẽ lập baseline và giới hạn thử nghiệm để tránh đẩy vấn đề lên OS như thế nào?
Một hệ thống sử dụng partitioning cho bảng dữ liệu lớn nhưng query xuyên nhiều partition vẫn chậm, bạn sẽ kiểm tra partition pruning, khóa truy vấn và tính phù hợp của thiết kế phân vùng như thế nào?
Một SAP HANA server xảy ra tình trạng CPU steal time cao trên hạ tầng ảo hóa, bạn sẽ phân biệt bottleneck của database với tài nguyên host và cách phối hợp nhà cung cấp hạ tầng ra sao?
Khi HANA backup theo lịch bị trùng với kỳ chạy batch SAP lớn, bạn sẽ đo tác động I/O và tính lại lịch sao lưu để không vượt SLA hoặc giảm khả năng khôi phục như thế nào?
Một lỗi truy vấn HANA chỉ xảy ra sau thay đổi statistics hoặc optimizer behavior, bạn sẽ thu thập plan trước/sau và chứng minh nguyên nhân mà không vội đổi tham số toàn hệ thống như thế nào?
Khi hệ thống HANA được nâng revision và một ứng dụng tùy chỉnh ngừng chạy dù database đã start, bạn sẽ kiểm tra compatibility, driver versions và regression test ở tầng ứng dụng như thế nào?
Một tenant HANA cần tách sang môi trường kiểm thử nhưng dữ liệu sản xuất chứa thông tin định danh, bạn sẽ tổ chức copy, masking, system isolation và kiểm tra quyền trước bàn giao như thế nào?
Khi đội HANA DBA và Basis cùng thay đổi thông số hiệu năng trong một sự cố, bạn sẽ thiết kế change log, giả thuyết đo đạc và thứ tự rollback để tránh không xác định được tác động như thế nào?
Một hệ thống HANA có transaction log tăng không kiểm soát vì một giao dịch kéo dài, bạn sẽ xác định transaction ownership, mức độ ảnh hưởng và phương án xử lý không làm mất tính nhất quán như thế nào?
Một failover drill chỉ kiểm tra truy cập bằng database client mà chưa chạy giao dịch SAP thực tế, bạn sẽ xây acceptance criteria xuyên database, ASCS, application và interface như thế nào?
Khi cần giữ backup HANA cho nhiều khoảng thời gian theo quy định, bạn sẽ thiết kế retention, encryption, key management và kiểm tra khả năng phục hồi bản backup cũ ra sao?
Một business user yêu cầu xóa dữ liệu cá nhân khỏi HANA trong khi backup nhiều năm vẫn còn chứa bản sao, bạn sẽ thiết kế quy trình quản trị vòng đời, thời hạn retention và các nghĩa vụ bảo vệ dữ liệu như thế nào?
Khi lên kế hoạch thay đổi hạ tầng HANA, bạn sẽ đánh giá tác động lên high availability, capacity, I/O latency, license và khả năng mở rộng trong ba năm tiếp theo như thế nào?
Một doanh nghiệp đang dùng SAP ECC và muốn chuyển sang SAP S/4HANA nhưng chưa thống nhất ưu tiên đổi mới quy trình hay bảo toàn tùy chỉnh cũ, bạn sẽ dẫn dắt lựa chọn greenfield, system conversion hoặc selective transition ra sao?
Trong giai đoạn Discover của SAP Activate, ban lãnh đạo chưa thống nhất mục tiêu kinh doanh cho chương trình S/4HANA, bạn sẽ xác định business case, phạm vi hệ thống và thước đo thành công ban đầu như thế nào?
Một dự án được phê duyệt ngân sách nhưng chưa rõ ai chịu trách nhiệm dữ liệu, tích hợp và vận hành sau go-live, bạn sẽ thiết kế project governance và RACI trong giai đoạn Prepare của SAP Activate như thế nào?
Khi chạy workshop fit-to-standard ở giai đoạn Explore, các phòng ban yêu cầu giữ mọi màn hình và quy trình cũ, bạn sẽ phân biệt requirement bắt buộc với thói quen sử dụng và cơ chế quyết định extension như thế nào?
Một nhóm xác định hàng trăm fit-gap items nhưng không có phân loại mức quan trọng, bạn sẽ lập backlog, quyết định cấu hình hay mở rộng và tiêu chí chốt phạm vi trước Realize như thế nào?
Một dự án S/4HANA chọn system conversion nhưng chỉ lập danh sách giao dịch ECC cũ cần chạy lại, bạn sẽ bổ sung Readiness Check, simplification items và phụ thuộc kỹ thuật nào vào kế hoạch như thế nào?
Khi kiểm tra custom code trước conversion phát hiện nhiều chương trình đọc trực tiếp bảng dữ liệu đã thay đổi ở S/4HANA, bạn sẽ tổ chức phân tích tác động, remediation và regression tests thế nào?
Một doanh nghiệp có nhiều đối tượng master data khách hàng và nhà cung cấp chưa đồng nhất, bạn sẽ đánh giá yêu cầu chuyển đổi Business Partner và CVI trước khi thực hiện S/4HANA conversion như thế nào?
Trong quá trình chuẩn bị chuyển đổi, một số add-ons không tương thích với bản S/4HANA đích, bạn sẽ xây inventory, kế hoạch thay thế hoặc nâng cấp và điểm ra quyết định như thế nào?
Một dự án muốn chuyển một hệ thống ECC đang vận hành sang S/4HANA nhưng thời gian downtime cho phép rất ngắn, bạn sẽ đánh giá chiến lược SUM/DMO, rehearsal và các yếu tố quyết định downtime thực tế ra sao?
Một doanh nghiệp cần chuyển cả cơ sở dữ liệu và phiên bản ứng dụng trong cùng chương trình, bạn sẽ phân biệt công việc migration nền tảng với conversion logic nghiệp vụ và thiết kế tiêu chí kiểm thử như thế nào?
Khi conversion rehearsal hoàn thành kỹ thuật nhưng số dư tồn kho và công nợ lệch so với nguồn, bạn sẽ thiết kế reconciliation theo company code, plant, document và posting period trước khi chấp nhận cutover như thế nào?
Một dự án greenfield cần nạp dữ liệu master và số dư đầu kỳ từ nhiều nguồn, bạn sẽ chọn thứ tự migration objects, mapping rule, data cleansing và phép kiểm chứng tính đầy đủ như thế nào?
Khi doanh nghiệp chỉ muốn chuyển dữ liệu lịch sử một phần sang hệ thống mới, bạn sẽ xác định yêu cầu truy cứu chứng từ cũ, retention và khả năng đối soát sau cutover ra sao?
Một chương trình SAP Activate phải tích hợp ERP với ngân hàng, kho và nền tảng thương mại điện tử, bạn sẽ xây danh mục interface, hợp đồng dữ liệu và kế hoạch cutover end-to-end như thế nào?
Một hệ thống có nhiều batch jobs gắn với giao dịch ECC cũ, khi chuyển S/4HANA bạn sẽ đánh giá tính tương thích, lịch chạy, user ownership và nguy cơ xử lý lại dữ liệu như thế nào?
Khi chuyển sang Fiori cho các vai trò nghiệp vụ cũ, bạn sẽ thiết kế mapping transaction-to-app, business catalogs, authorization tests và chương trình đào tạo người dùng như thế nào?
Một đợt kiểm thử UAT chỉ thử quy trình mua hàng thường ngày mà chưa thử ngoại lệ cuối tháng, bạn sẽ xây danh sách kịch bản nghiệp vụ trọng yếu và dữ liệu test trước go-live như thế nào?
Một dự án yêu cầu kiểm thử performance trên S/4HANA bằng dữ liệu thật nhưng môi trường QA có dung lượng quá nhỏ, bạn sẽ thiết kế bài kiểm thử quy mô và bảo vệ dữ liệu nhạy cảm như thế nào?
Khi cấu hình mới được transport qua nhiều lần rehearsal nhưng các môi trường phát sinh drift, bạn sẽ áp dụng change freeze, baseline configuration và kiểm tra trạng thái transport trước cutover như thế nào?
Một nhóm đặt lịch cutover chỉ theo thời gian kỹ thuật của conversion, bỏ qua công việc khóa giao dịch, nạp dữ liệu, đối soát và duyệt nghiệp vụ, bạn sẽ lập dependency-based runbook ra sao?
Trong đêm cutover, một job migration kéo dài vượt mốc kế hoạch nhưng hệ thống nguồn vẫn có giao dịch mới, bạn sẽ xác định điểm đóng băng dữ liệu, điều kiện tiếp tục và phương án quay lui như thế nào?
Một tổ chức tuyên bố rollback bằng cách mở lại hệ thống cũ dù đã có giao dịch được nhập ở S/4HANA mới, bạn sẽ đánh giá tính hai chiều của dữ liệu và đặt mốc quyết định go/no-go như thế nào?
Khi conversion có hàng chục tác vụ song song và mỗi nhóm báo tiến độ theo cách khác nhau, bạn sẽ xây war room, checklist xác nhận mốc và quy tắc escalation giữa Basis, HANA, chức năng và tích hợp ra sao?
Một doanh nghiệp có nhiều timezone và kho hàng hoạt động 24/7, bạn sẽ xác định thứ tự đóng giao dịch theo địa điểm, thời điểm cut-off và cách thông báo cho người dùng trước go-live như thế nào?
Một bản rehearsal cutover thất bại vì thiếu quyền của tài khoản batch dùng khi migration, bạn sẽ xây danh mục technical users, dry-run access validation và cơ chế kiểm soát quyền tối thiểu như thế nào?
Khi một bước conversion tạo log lỗi khó liên kết với đối tượng nghiệp vụ, bạn sẽ thiết kế cách thu thập bằng chứng, phân loại lỗi và quy trình sửa rồi chạy lại từng giai đoạn như thế nào?
Một tổ chức có kế hoạch go-live S/4HANA vào thứ Hai nhưng chưa hoàn thành đối soát GL và tồn kho, bạn sẽ xác định bộ tiêu chí go/no-go bắt buộc và quyền ký duyệt của từng business owner như thế nào?
Sau khi go-live S/4HANA, người dùng báo tạo đơn bán hàng được nhưng bước xuất hóa đơn thất bại ở một số company code, bạn sẽ thiết kế hypercare triage xuyên SD, FI, authorization và interface như thế nào?
Một hệ thống S/4HANA mới chạy ổn giờ đầu nhưng batch interface cuối ngày làm queue tích tụ và khóa giao dịch, bạn sẽ tổ chức giám sát tăng cường và kế hoạch điều phối tải trong hypercare như thế nào?
Trong tuần đầu sau triển khai, số ticket hỗ trợ tăng cao nhưng có nhiều lỗi thao tác do giao diện mới, bạn sẽ phân loại defect kỹ thuật, thiếu đào tạo và thay đổi quy trình để ưu tiên xử lý ra sao?
Một số người dùng vẫn nhập liệu trên hệ thống cũ sau cutover vì còn shortcut và quyền truy cập, bạn sẽ thiết kế biện pháp read-only, chuyển hướng và kiểm tra giao dịch ngoài quy trình như thế nào?
Khi đội dự án phát hiện dữ liệu master migration bị sai ở một số đối tượng, bạn sẽ xác định phương án sửa tại nguồn hay tại đích và kiểm soát tác động dây chuyền lên chứng từ đã phát sinh như thế nào?
Một công ty muốn kết thúc hypercare sau hai tuần dù còn nhiều lỗi mức trung bình lặp lại, bạn sẽ xây tiêu chí exit dựa vào số ticket, severity, xu hướng SLA và năng lực đội vận hành thường trực như thế nào?
Khi chuyển trách nhiệm từ đội dự án cho Basis và application support sau hypercare, bạn sẽ bàn giao runbook, kiến trúc, tài khoản, job schedule, backup/DR và quyền xử lý sự cố như thế nào?
Một dự án SAP Activate đã triển khai xong nhưng chưa đo được cải thiện kinh doanh so với mục tiêu ban đầu, bạn sẽ thiết kế theo dõi KPI hậu triển khai và chu trình cải tiến vận hành như thế nào?
Khi ban quản lý muốn mở rộng rollout S/4HANA sang quốc gia tiếp theo, bạn sẽ sử dụng lessons learned từ đợt đầu để chuẩn hóa template, đánh giá localization và giảm rủi ro chuyển đổi như thế nào?
Một đơn vị sử dụng SAP S/4HANA Cloud với phạm vi quản trị được nhà cung cấp kiểm soát khác hệ thống on-premise, bạn sẽ xác định ranh giới trách nhiệm Basis và giới hạn lựa chọn kỹ thuật trước khi lập runbook như thế nào?
Trong giai đoạn sau triển khai, một lỗi dữ liệu nghiêm trọng yêu cầu hotfix nhanh nhưng đội kiểm toán yêu cầu truy xuất mọi thay đổi, bạn sẽ thiết kế emergency change với kiểm thử tối thiểu, ghi dấu và review hậu thay đổi ra sao?
Một chương trình chuyển đổi SAP thành công về kỹ thuật nhưng người dùng không áp dụng Fiori và tiếp tục xử lý ngoài hệ thống, bạn sẽ tổ chức đo adoption, đào tạo theo vai trò và cải tiến trải nghiệm để hiện thực hóa lợi ích như thế nào?
