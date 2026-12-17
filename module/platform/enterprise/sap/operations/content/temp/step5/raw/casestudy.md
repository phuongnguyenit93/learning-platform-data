Một hệ thống SAP ERP đang chạy ổn định bỗng chậm trên mọi giao dịch đầu giờ sáng, trong khi CPU ứng dụng chưa tăng rõ rệt; nhóm Basis cần khoanh vùng từ workload, work process và phụ thuộc hạ tầng.
Một nhóm người dùng chỉ gặp timeout khi chạy giao dịch cuối kỳ, còn các giao dịch nhập liệu khác bình thường; đội vận hành phải phân biệt vấn đề truy vấn, khóa dữ liệu và tải hệ thống.
Một job xử lý hóa đơn trong SM37 chuyển trạng thái canceled mỗi đêm sau khi môi trường nhận bản vá, nhưng người dùng chỉ cung cấp tên job; nhóm Basis cần tổ chức thu thập log và bằng chứng lỗi.
Một chương trình ABAP đột ngột tạo nhiều short dump ở ST22 sau lần triển khai mới, trong khi cùng chức năng ở QAS không có lỗi; đội vận hành cần phân tách ảnh hưởng transport, dữ liệu và cấu hình.
Một người dùng báo ứng dụng SAP GUI bị treo rồi tự phục hồi, còn system log SM21 xuất hiện nhiều cảnh báo cùng thời điểm; nhóm hỗ trợ cần lập chuỗi thời gian sự kiện để xác định nguyên nhân.
Một ứng dụng định kỳ bị thiếu work process khả dụng do nhiều chương trình chạy song song, khiến thời gian phản hồi tương tác tăng; nhóm Basis cần đánh giá cấu hình instance và lịch job.
Một giao dịch có thời gian đáp ứng cao nhưng phần lớn thời gian nằm ở database, còn nhóm phát triển muốn tăng số dialog work process; đội vận hành cần thu thập chỉ số trước khi thay đổi.
Một báo cáo chạy nhanh tại DEV nhưng chậm ở PRD dù cùng mã nguồn, trong khi quy mô dữ liệu và thống kê database khác nhau; nhóm cần thiết kế phép so sánh hiệu năng phù hợp.
Một instance SAP thường xuyên tăng dùng bộ nhớ đến sát ngưỡng và có tiến trình bị hệ điều hành chấm dứt, nhưng dashboard chỉ theo dõi CPU; đội Basis cần đánh giá giám sát RAM và giới hạn tài nguyên.
Một nhân viên báo không thể lưu đơn hàng sau khi một phiên làm việc khác bị ngắt, còn SM12 có nhiều lock tồn tại lâu; nhóm vận hành cần phân biệt lock hợp lệ với lock bất thường.
Một đơn hàng hiển thị đã lưu nhưng cập nhật dữ liệu phía sau thất bại, trong khi SM13 ghi nhận lỗi update task; nhóm Basis cần lập kế hoạch điều tra mà không làm trùng giao dịch.
Một hệ thống gặp lỗi tắc nghẽn spool khi xuất hàng nghìn hóa đơn, khiến SP01 tăng đột biến và ổ đĩa đầy; đội vận hành cần đánh giá hàng đợi, thiết bị in và dữ liệu tạm.
Một bộ phận in chứng từ từ SAP GUI nhưng bản in đến sai máy sau khi đổi cấu hình máy chủ, trong khi spool request đã hoàn tất; nhóm hỗ trợ cần kiểm tra ánh xạ thiết bị và quyền.
Một chương trình giao tiếp đối tác qua RFC bắt đầu lỗi sau khi thay mật khẩu technical user, còn kết nối SM59 vẫn lưu credential cũ; nhóm vận hành cần xử lý sự cố mà không lộ secret.
Một dịch vụ web trên SAP trả HTTP 503 sau thay đổi cấu hình, dù application server vẫn hoạt động; nhóm Basis cần kiểm tra ICM, service endpoint và tuyến mạng theo từng tầng.
Một API OData không truy cập được chỉ trên môi trường QAS, trong khi HTTP listener và mạng đều bình thường; đội vận hành cần đối chiếu trạng thái dịch vụ SICF và cấu hình liên quan.
Một trang Fiori Launchpad tải được nhưng một số ứng dụng hiển thị trắng sau deploy, trong khi SAP GUI vẫn dùng tốt; nhóm hỗ trợ cần tách lỗi giao diện, cache, quyền và dịch vụ backend.
Một tenant SAP có thể đăng nhập bằng tài khoản quản trị nhưng người dùng nghiệp vụ liên tục bị văng khỏi phiên, khiến helpdesk quy lỗi cho mật khẩu; nhóm Basis cần kiểm tra session và log xác thực.
Một thay đổi load balancer khiến một số người dùng bị chuyển liên tục giữa các application instance, gây mất phiên đăng nhập; đội vận hành cần phân tích stickiness và health check.
Một cơ chế giám sát chỉ cảnh báo khi toàn bộ hệ thống SAP ngừng hoạt động, nhưng job kế toán trọng yếu có thể lỗi nhiều giờ mà không bị phát hiện; nhóm cần thiết kế giám sát theo dịch vụ.
Một dashboard giám sát hiển thị hệ thống xanh do ping thành công, trong khi người dùng không thể thực hiện giao dịch tạo đơn; đội vận hành cần định nghĩa synthetic transaction và SLA nghiệp vụ.
Một landscape SAP có các instance thuộc nhiều múi giờ và đồng hồ lệch nhau, khiến log từ ST22, SM21 và hệ điều hành khó ghép; nhóm cần đồng bộ thời gian và phân tích correlation.
Một hệ thống SAP nhận cảnh báo số lượng user session tăng gấp ba sau giờ cao điểm, nhưng nhóm chưa rõ đây là tải thật hay session tồn đọng; đội Basis cần thiết kế tiêu chí điều tra.
Một job hàng loạt bị trễ mỗi cuối tháng dù không lỗi và CPU vẫn còn dư, do nhiều tác vụ phụ thuộc cùng resource; đội vận hành cần phân tích critical path và chiến lược xếp lịch.
Một chương trình đọc file giao tiếp từ AL11 gặp lỗi chỉ khi chạy bằng job nền, còn chạy tương tác thành công; nhóm Basis cần đánh giá quyền filesystem và môi trường thực thi.
Một công cụ giao tiếp đặt file trên thư mục chia sẻ nhưng đổi mount path sau bảo trì, khiến job vẫn chạy xanh dù không đọc được file mới; đội vận hành cần thiết kế kiểm tra dữ liệu đầu vào.
Một số lỗi DNS chỉ xuất hiện ở một SAP application server sau khi bổ sung instance, gây kết nối RFC thất bại ngẫu nhiên; nhóm cần so sánh resolver và cấu hình mạng của các node.
Một chứng thư TLS sắp hết hạn trên endpoint SAP nhưng lịch giám sát chỉ kiểm tra ứng dụng có trả HTTP hay không; đội vận hành cần bổ sung cảnh báo vòng đời chứng thư và trách nhiệm thay mới.
Một chứng thư mới được nhập vào STRUST nhưng client ngoài vẫn báo không tin cậy do thiếu intermediate CA; nhóm Basis cần xác minh chuỗi tin cậy và phạm vi phân phối.
Một dịch vụ tích hợp hoạt động qua HTTP không mã hóa trong mạng nội bộ và nhóm đề xuất chỉ dựa vào firewall để bảo vệ, dù trao đổi dữ liệu nhân sự; đội vận hành cần đánh giá kênh truyền và mức rủi ro.
Một thay đổi profile parameter tại một instance không xuất hiện ở các node còn lại sau restart, khiến hành vi người dùng phụ thuộc máy được định tuyến; nhóm Basis cần kiểm soát cấu hình đồng nhất.
Một system parameter được chỉnh trực tiếp trên production để khắc phục chậm nhưng không có record thay đổi, khiến sự cố tái hiện sau reboot; đội vận hành cần lập quy trình configuration management.
Một đội bảo trì dự định tăng số background work process trước đợt chốt sổ nhưng chưa phân tích ảnh hưởng tới dialog và memory; nhóm cần đánh giá capacity với tải mô phỏng.
Một ứng dụng SAP chạy trong môi trường ảo hóa có mức CPU steal cao, trong khi báo cáo hệ điều hành khách chỉ thể hiện CPU bận; nhóm vận hành cần đối chiếu metric giữa các lớp.
Một hệ thống chậm kéo dài sau khi storage chuyển sang chế độ degraded, nhưng các chỉ số SQL vẫn có lúc bình thường; nhóm Basis cần phân tích độ trễ I/O và dependency hạ tầng.
Một máy ứng dụng gặp lỗi hết dung lượng thư mục log, khiến tác vụ ghi log thất bại và service gián đoạn; đội vận hành cần thiết kế retention, rotation và giám sát ngưỡng.
Một bản backup filesystem do đội hạ tầng thực hiện được coi là đủ cho hệ thống SAP, nhưng đội ứng dụng chưa xác định database consistency; nhóm cần đánh giá phương án phục hồi phù hợp.
Một cuộc kiểm tra bảo mật phát hiện tài khoản SAP* và các tài khoản đặc quyền không được rà soát định kỳ; đội Basis cần lập kế hoạch kiểm soát cấu hình và theo dõi đăng nhập.
Một hệ thống có user giao tiếp dùng chung cho nhiều giao diện RFC, khiến khi một giao diện lỗi không truy được trách nhiệm và phải đổi mật khẩu hàng loạt; nhóm cần thiết kế phân tách technical identity.
Một ứng dụng SAP phát hành thay đổi vào giờ cao điểm nhưng chưa có phương án rollback, khiến phải tắt dịch vụ lâu để điều tra; nhóm vận hành cần thiết kế change window và go/no-go gate.
Một nhóm helpdesk nhận yêu cầu tạo user hàng loạt nhưng thông tin tổ chức và thời hạn truy cập chưa được phê duyệt, khiến rủi ro cấp thừa quyền; đội Basis cần xác định workflow và chứng từ kiểm soát.
Một nhân viên mới được cấp nhiều vai trò trong PFCG chỉ vì cần mở một giao dịch, nhưng một số vai trò chứa chức năng tài chính nhạy cảm; nhóm an ninh cần rà nguyên tắc quyền tối thiểu.
Một người dùng không mở được giao dịch SAP dù menu và role có vẻ đã gán, trong khi SU53 chỉ phản ánh một kiểm tra gần nhất; nhóm hỗ trợ cần thu thập ngữ cảnh để xác định thiếu quyền.
Một vai trò PFCG mới đã transport đến QAS nhưng authorization profile chưa được tạo hoặc cập nhật đúng, khiến phân quyền không có hiệu lực; nhóm Basis cần kiểm tra vòng đời role.
Một nhóm sao chép vai trò sản xuất từ người giữ quyền cao sang nhân viên mới để xử lý khẩn, khiến người này có quyền ngoài phạm vi công việc; đội vận hành cần xây quy trình cấp quyền tạm thời.
Một tài khoản của nhân viên nghỉ việc vẫn hoạt động ở các hệ thống SAP vệ tinh do HR và IAM đồng bộ chậm, khiến báo cáo kiểm toán có ngoại lệ; nhóm cần thiết kế quy trình thu hồi nhất quán.
Một công ty sử dụng user loại dialog cho job nền, khiến tài khoản bị khóa khi chính sách mật khẩu thay đổi và job dừng; nhóm cần xem lựa chọn loại tài khoản và kiểm soát sử dụng.
Một technical user có quyền ghi vào bảng nhạy cảm nhưng chỉ được yêu cầu đọc dữ liệu để đối soát, làm tăng phạm vi ảnh hưởng nếu credential bị lộ; đội an ninh cần thiết kế role riêng.
Một quyền truy cập dữ liệu tài chính được hạn chế theo company code trên màn hình nhưng báo cáo tự tạo lại đọc toàn bộ tổ chức, khiến người dùng thấy dữ liệu không được phép; nhóm cần kiểm tra object quyền.
Một dự án tách người tạo nhà cung cấp và người phê duyệt thanh toán, nhưng một composite role cho phép cùng người thực hiện cả hai; đội vận hành cần đánh giá xung đột SoD và ngoại lệ.
Một đợt kiểm toán phát hiện giao dịch nhạy cảm đã được dùng ngoài giờ nhưng hệ thống không lưu đủ dấu vết để xác định lý do; nhóm an ninh cần xây chính sách audit log phù hợp.
Một user quản trị bị khóa giữa đợt sự cố nghiêm trọng, còn nhóm hỗ trợ không có quy trình cấp quyền break-glass đã phê duyệt; đội Basis cần thiết kế đường khôi phục quyền có kiểm toán.
Một doanh nghiệp dùng quyền rộng SAP_ALL trên nhiều tài khoản hỗ trợ để giải quyết ticket nhanh, nhưng không có cơ chế kiểm soát thời hạn; nhóm cần đánh giá rủi ro và lộ trình thu hẹp quyền.
Một ứng dụng Fiori Launchpad đã có business catalog nhưng người dùng vẫn lỗi khi gọi backend, khiến nhóm tưởng chỉ cấp thêm tile là đủ; đội an ninh cần đối chiếu quyền frontend và backend.
Một nhóm muốn triển khai SSO cho SAP GUI và ứng dụng web, nhưng các môi trường có phương thức xác thực và trust khác nhau; đội vận hành cần thiết kế cách kiểm thử luồng đăng nhập.
Một tài khoản service tích hợp mất quyền sau khi đội an ninh dọn role không dùng, khiến dữ liệu đối tác không được truyền; nhóm cần thiết kế báo cáo phụ thuộc giữa user, role và interface.
Một kỹ sư kiểm tra lỗi phân quyền bằng tài khoản quản trị nên không tái hiện được lỗi của nhân viên kinh doanh, dẫn tới đóng ticket sai; nhóm hỗ trợ cần xây kịch bản thử bằng danh tính phù hợp.
Một nhân viên chuyển từ chi nhánh này sang chi nhánh khác nhưng role cũ chưa được xóa, nên có thể xem dữ liệu cả hai nơi; đội IAM cần tổ chức rà soát quyền theo sự kiện nhân sự.
Một nhóm muốn cho phép nhà cung cấp ngoài truy cập SAP trong một tháng để hỗ trợ triển khai, nhưng họ yêu cầu tài khoản không hết hạn; đội vận hành cần quy định thời hạn và giám sát truy cập.
Một cấu hình giới hạn quyền theo organizational level trong PFCG được thay đổi sau tái cơ cấu, khiến role tại PRD khác tài liệu phê duyệt; đội Basis cần kiểm soát vận chuyển và rà hậu triển khai.
Một ứng dụng mới cần đọc dữ liệu HANA qua database user, nhưng developer xin quyền quản trị toàn database vì schema chưa rõ; nhóm cần thiết kế technical user theo schema và thao tác.
Một đơn vị muốn ẩn lương trong báo cáo nhưng chỉ cấu hình ẩn cột ở giao diện, trong khi backend vẫn trả dữ liệu chi tiết; nhóm an ninh SAP cần xác định tầng bắt buộc thi hành quyền.
Một khóa riêng của chứng thư trong hệ thống SAP được sao chép thủ công qua email để cấu hình nhiều môi trường, khiến khó kiểm soát người giữ bản sao; đội vận hành cần tổ chức quản lý secret.
Một quy trình audit xác thực thấy thời gian máy của các SAP instance lệch nhau, khiến chuỗi đăng nhập và thay đổi quyền không khớp; nhóm cần cải thiện log integrity và đồng bộ thời gian.
Một lệnh reset mật khẩu hàng loạt được thực hiện trước kỳ nghỉ nhưng không thông báo hệ thống tích hợp, làm hàng chục kết nối ngừng hoạt động; đội Basis cần điều phối credential rotation.
Một cuộc rà SoD phát hiện một giao diện robot có thể tạo và phê duyệt cùng loại chứng từ, dù người vận hành thủ công bị giới hạn; nhóm cần đánh giá cả technical user và quy trình bù trừ.
Một yêu cầu tăng quyền khẩn cấp của giám đốc tài chính được duyệt qua tin nhắn cá nhân mà không có ticket, khiến audit thiếu dấu vết; đội quản trị cần xác định ngưỡng phê duyệt và lưu bằng chứng.
Một công ty có DEV, QAS và PRD nhưng một kỹ sư chỉnh cấu hình nghiệp vụ trực tiếp trong PRD, khiến lần transport sau ghi đè thay đổi; nhóm Basis cần thiết kế quy trình quản lý cấu hình.
Một gói transport Workbench chứa thay đổi chương trình ABAP được đưa vào PRD trước transport customizing phụ thuộc, khiến ứng dụng không chạy; nhóm cần thiết kế dependency và thứ tự nhập.
Một transport chạy xanh trong STMS nhưng nghiệp vụ sau đó trả kết quả sai do dữ liệu cấu hình chưa được chuyển, khiến team coi trạng thái import là dấu hiệu hoàn tất; nhóm cần xác định kiểm tra hậu transport.
Một dự án có nhiều nhánh phát triển cùng sửa đối tượng SAP, khiến import transport từ nhánh khác ghi đè thay đổi quan trọng; nhóm cần đánh giá conflict, version và chính sách khóa.
Một thay đổi customizing được ghi vào transport thuộc client DEV không đúng mục tiêu, khiến khi nhập QAS không có tác động như dự kiến; đội Basis cần xác định phạm vi client-dependent.
Một hệ thống transport route đặt sai điểm đích giữa sandbox và QAS, khiến các yêu cầu thử nghiệm đi lạc sang môi trường chuẩn bị UAT; nhóm cần kiểm tra TMS domain và tuyến vận chuyển.
Một yêu cầu import transport khẩn cấp ngoài cửa sổ change không có rollback plan, dù chứa đối tượng liên quan lập hóa đơn; nhóm cần thiết kế emergency change và bằng chứng phê duyệt.
Một đợt triển khai có hàng chục transport của nhiều nhóm, nhưng danh sách thủ công không ghi dependencies, khiến nhập sai thứ tự; đội Basis cần tạo release manifest và gate xác nhận.
Một transport lên QAS hiển thị return code cảnh báo, nhưng team không đọc log chi tiết và vẫn cho phép go-live; nhóm cần thiết kế tiêu chí phân loại return code và rủi ro.
Một nhà phát triển sửa trực tiếp chương trình tại PRD để hotfix và quên đồng bộ DEV, khiến bản phát hành kế tiếp xóa hotfix; nhóm cần xây quy trình retrofit và kiểm soát sai lệch.
Một hệ thống SAP có nhiều client dùng chung instance nhưng nhóm coi transport và dữ liệu chủ luôn được chuyển giống nhau giữa client; đội Basis cần đánh giá loại đối tượng và client settings.
Một nhóm định sao chép client PRD đầy đủ sang DEV để tái hiện lỗi, nhưng dữ liệu nhân sự và thông tin khách hàng còn nguyên; đội vận hành cần thiết kế masking và kiểm soát mục đích.
Một client copy lớn được khởi chạy đúng giờ làm việc và khiến hạ tầng database quá tải, trong khi các hệ thống chia sẻ tài nguyên; nhóm cần thiết kế sizing và maintenance window.
Một lần client copy dừng giữa chừng để lại cấu hình không nhất quán, nhưng đội dự án muốn cho user test ngay trên client đó; nhóm Basis cần xác định tiêu chí kiểm tra trước khi mở lại.
Một môi trường QAS được refresh từ PRD rồi mất toàn bộ kết nối tới hệ thống giả lập do cấu hình endpoint bị ghi đè, khiến test gọi vào đối tác thật; nhóm cần lập post-copy checklist.
Một bản phát hành cần vận chuyển cả role PFCG, workflow và object ABAP, nhưng nhóm thực hiện các phần riêng mà không có smoke test tích hợp; đội Basis cần xây release bundle kiểm soát.
Một đội dùng ChaRM hoặc workflow quản lý change nhưng vẫn giữ bảng Excel riêng để duyệt nhập PRD, khiến trạng thái sai lệch; nhóm cần lựa chọn nguồn dữ liệu quản trị thay đổi.
Một lỗi xuất hiện chỉ trên PRD sau import, do phiên bản enhancement và support package khác QAS, khiến so sánh source code đơn thuần không đủ; đội Basis cần rà baseline môi trường.
Một hệ thống có các transport từ nhiều quốc gia triển khai đồng thời, nhưng các nước chia sẻ một đường nhập PRD và yêu cầu giờ cutover khác nhau; nhóm cần thiết kế lịch và ownership.
Một transport nội bộ cần được rollback nhưng SAP không có cơ chế undo chung cho mọi loại thay đổi, khiến nhóm nghĩ chỉ cần nhập transport cũ; đội Basis cần xác định kế hoạch phục hồi theo đối tượng.
Một nhóm đóng gói hotfix cùng với tính năng chưa nghiệm thu trong một transport, khiến không thể phát hành riêng bản sửa khẩn; đội phát triển và Basis cần thiết kế phạm vi transport.
Một gói thay đổi được import sang QAS nhưng không có tài khoản test với quyền tối thiểu nên bỏ sót lỗi authorizations; đội vận hành cần xây kiểm thử gắn với release gate.
Một kế hoạch cutover yêu cầu khóa thay đổi cấu hình trước go-live nhưng nhiều transport mới vẫn được cấp phép ngoài danh sách, khiến baseline trôi; nhóm cần thiết kế freeze và kiểm soát ngoại lệ.
Một doanh nghiệp muốn giữ trace từ ticket tới transport ID, test evidence và lần nhập PRD, nhưng hiện các dữ liệu nằm ở ba công cụ không liên kết; đội Basis cần tổ chức audit trail.
Một hệ thống SAP HANA tăng trưởng dữ liệu liên tục nhưng cảnh báo lưu trữ chỉ theo dung lượng tổng máy, khiến một volume log riêng hết chỗ trước; đội DBA cần xây giám sát dung lượng theo vùng.
Một tenant HANA không khởi động được sau bảo trì trong khi SYSTEMDB vẫn hoạt động, khiến đội vận hành nhầm rằng toàn bộ database khỏe; nhóm cần xác định đơn vị health check.
Một cluster HANA có nhiều tenant nhưng kế hoạch backup chỉ ghi nhận một job database mỗi đêm, làm nhóm không rõ tenant nào được bảo vệ; đội DBA cần kiểm kê và xác minh phạm vi backup.
Một bản full backup HANA được đánh dấu thành công nhưng bản khôi phục thử không thể tiến tới mốc mong muốn do thiếu log backup; đội vận hành cần thiết kế chuỗi phục hồi và chứng cứ.
Một chính sách backup HANA chạy vào giờ cao điểm làm latency giao dịch tăng rõ rệt, nhưng đội DBA muốn tiếp tục vì giữ được lịch; nhóm cần cân bằng RPO, tải hệ thống và cửa sổ sao lưu.
Một nhóm lưu backup dữ liệu và backup log trên cùng hệ thống lưu trữ với database chính, khiến sự cố mất thiết bị có thể phá cả nguồn lẫn bản sao; đội DBA cần đánh giá vùng lỗi và offsite.
Một bản backup HANA được đẩy lên object storage nhưng quyền truy cập cho phép bất kỳ người dùng dự án xóa bản sao, khiến phương án khôi phục dễ bị phá; nhóm cần thiết kế immutability và quyền.
Một bài diễn tập restore HANA vào sandbox phát hiện không có credential giải mã backup, dù backup vẫn tạo được hàng ngày; đội vận hành cần rà phụ thuộc key management trước thảm họa.
Một hệ thống HANA có RPO 15 phút trên giấy nhưng log backup đang chạy cách 30 phút và nhiều lần bỏ lỡ, khiến cam kết không đạt; nhóm cần thiết kế theo dõi thực tế mức mất dữ liệu.
Một kế hoạch khôi phục HANA chỉ thử database mà bỏ qua cấu hình SAP application và các kết nối middleware, khiến ứng dụng không thể phục vụ người dùng sau restore; nhóm cần thử toàn chuỗi.
Một môi trường có HANA system replication đồng bộ nhưng đội ngũ coi replication như bản backup lịch sử, khiến lỗi xóa dữ liệu có thể lan sang site phụ; nhóm cần phân biệt HA và backup.
Một hạ tầng HANA system replication mất kết nối giữa primary và secondary, nhưng dashboard chỉ hiển thị hai node cùng còn hoạt động; đội DBA cần giám sát trạng thái đồng bộ và độ trễ.
Một cơ chế failover tự động cho HANA chưa thử tình huống split-brain, khiến hai site có thể tự cho mình là primary sau sự cố mạng; nhóm cần xác định cơ chế fencing và quy trình thử.
Một cuộc diễn tập DR chuyển primary HANA sang vùng dự phòng nhưng user SAP vẫn kết nối địa chỉ cũ, khiến báo cáo thời gian phục hồi không phản ánh dịch vụ thật; đội DBA cần kiểm tra routing.
Một nhóm muốn giảm RTO bằng cách lưu replica ở site xa nhưng đường truyền có độ trễ lớn và ảnh hưởng transaction, khiến cấu hình đồng bộ không còn phù hợp; nhóm cần đánh giá kiến trúc replication.
Một tác vụ HANA delta merge chậm bất thường và ảnh hưởng hiệu năng truy vấn sau đợt nhập dữ liệu lớn, nhưng đội ngũ chưa xác định mức memory headroom; nhóm cần phân tích workload và vận hành.
Một bảng HANA tăng nhanh ở cả row count và memory footprint nhưng báo cáo dung lượng không phân biệt compression với dữ liệu thô, khiến capacity forecast sai; nhóm cần thiết kế đo lường phù hợp.
Một truy vấn HANA có plan thay đổi sau cập nhật thống kê và chạy chậm tại PROD, khiến các team đề nghị thêm bộ nhớ ngay; đội DBA cần kiểm tra plan, chỉ số và yếu tố dữ liệu.
Một hệ thống HANA sử dụng memory gần ngưỡng giới hạn và thỉnh thoảng bị out-of-memory khi chạy báo cáo cuối kỳ; nhóm cần xây kế hoạch tối ưu truy vấn và kiểm soát concurrency.
Một ứng dụng ghi dữ liệu lớn vào HANA nhưng log volume tăng rất nhanh và job backup log không theo kịp, khiến database có nguy cơ ngừng ghi; đội DBA cần thiết kế ngưỡng cảnh báo.
Một nhiệm vụ housekeeping HANA dự định xóa backup cũ để giải phóng dung lượng nhưng không kiểm tra backup chain cần cho point-in-time recovery, khiến khôi phục lịch sử có thể mất; nhóm cần đánh giá.
Một bản cập nhật revision HANA đã được cài trên DEV nhưng production khác topology và có high availability, khiến kế hoạch downtime từ DEV không đại diện; nhóm cần xác định rehearsals phù hợp.
Một cảnh báo certificate của HANA database xuất hiện sau thay đổi host name, nhưng đội ngũ định tắt xác minh TLS để kết nối nhanh; nhóm cần phân tích trust chain và tên máy.
Một data integration service dùng database credential HANA toàn quyền để chạy báo cáo, khiến kiểm toán yêu cầu tách quyền và không lưu mật khẩu trong source; đội DBA cần thiết kế identity và rotation.
Một tenant HANA bị chậm khi cùng giờ với tenant khác trên cùng host do tranh tài nguyên, nhưng mỗi đội chỉ theo dõi dashboard riêng; nhóm cần xây capacity model ở mức platform.
Một môi trường HANA cần lưu retention log để phục vụ kiểm toán, nhưng cơ chế tự động xóa log hoạt động không đồng bộ với quy định; đội vận hành cần cân bằng retention và dung lượng.
Một hệ thống SAP đã có backup hằng ngày nhưng chưa thử đọc lại dữ liệu nghiệp vụ sau restore, khiến đội DBA chỉ xác minh service up; nhóm cần thiết kế restore validation tới giao dịch mẫu.
Một bản backup HANA hoàn tất với cảnh báo nhỏ trong log nhưng đội vận hành đánh dấu thành công không điều kiện, khiến một tenant bị loại khỏi lịch; nhóm cần xây tiêu chí kiểm tra và escalation.
Một site HANA dự phòng ở vùng khác thường xuyên trễ replication sau batch cuối ngày, nhưng báo cáo RPO chỉ đo khi hệ thống ít tải; nhóm cần thiết kế phép đo dưới tải đại diện.
Một ứng dụng dùng nhiều kết nối HANA trong connection pool, nhưng sau failover vẫn giữ các socket lỗi và không phục hồi tự động; nhóm cần phối hợp application reconnect và DR drill.
Một tổ chức dự định đổi storage HANA sang lớp rẻ hơn, nhưng chưa xác nhận I/O latency và throughput cho log/data volumes; đội DBA cần thiết kế benchmark và phương án rollback.
Một nhóm chạy HANA backup vào cùng giờ với nhiều batch BW khiến thời gian hoàn tất kéo dài, nhưng cả hai lịch đều được coi bắt buộc; nhóm cần điều phối dependency và resource contention.
Một sự cố HANA nghiêm trọng xảy ra ngoài giờ nhưng phân công on-call không nêu ai được quyền thực hiện failover, khiến RTO thực tế vượt cam kết; đội vận hành cần xác định runbook và quyền.
Một bộ phận quản trị đề xuất dùng tài khoản SYSTEM trong mọi script bảo trì HANA để đơn giản hóa, khiến quyền đặc biệt khó kiểm toán; nhóm cần thiết kế technical users theo mục đích.
Một nhóm muốn lưu backup HANA ở vị trí khác quốc gia nhưng dữ liệu tài chính bị ràng buộc lưu trú theo khu vực, khiến DR plan có rủi ro tuân thủ; đội vận hành cần xác định vị trí hợp lệ.
Một hệ thống SAP phải phục vụ 24/7 nhưng kế hoạch vá hệ điều hành và HANA dùng một maintenance window chung chưa kiểm tra thứ tự dừng và khởi động; nhóm cần thiết kế dependency.
Một kế hoạch cập nhật SAP kernel được soạn chỉ từ release notes chung mà không kiểm tra phiên bản tương thích với OS và database hiện tại; đội Basis cần tổ chức precheck và rehearsal.
Một bản vá SAP Note được áp dụng bằng SNOTE trong DEV nhưng thao tác đối chiếu version và tác động nghiệp vụ còn thiếu, khiến QAS gặp hồi quy; nhóm cần thiết kế quy trình đánh giá và test.
Một nhóm áp dụng support package cho hệ thống SAP gần cuối năm tài chính, nhưng chưa có baseline về hiệu năng và kết quả giao dịch; đội vận hành cần xác định điều kiện go/no-go.
Một kế hoạch nâng cấp bằng SUM bị ngừng giữa một bước quan trọng, khiến đội ngũ muốn khởi động lại toàn bộ mà chưa đọc log pha hiện tại; nhóm cần tổ chức recovery theo trạng thái thực.
Một hệ thống cần cập nhật cả add-on đối tác nhưng Maintenance Planner chưa xác nhận tương thích của toàn stack, khiến bước cài đặt có nguy cơ dừng; nhóm cần kiểm tra dependency.
Một upgrade SAP S/4HANA thành công kỹ thuật nhưng một business function cũ không còn chạy vì cấu hình tùy chỉnh, khiến nhóm nhận ra test chỉ phủ login; đội vận hành cần thiết kế smoke test.
Một môi trường SAP nhiều interface có job bận khi chuẩn bị nâng cấp, nhưng kế hoạch downtime không bao gồm tạm ngưng dữ liệu đến từ middleware; nhóm cần xây checklist đóng/mở interface.
Một bản nâng version SAP kernel đi kèm thay đổi tham số profile mặc định, khiến throughput giảm dù không có code change; nhóm cần lập cơ sở so sánh và theo dõi sau patch.
Một hệ thống không có dữ liệu snapshot trước khi upgrade và không lưu phiên bản cấu hình cũ, khiến sự cố sau nâng cấp khó khoanh vùng; đội Basis cần thiết kế baseline artifact.
Một dự án muốn giảm downtime khi nâng S/4HANA bằng parallel work nhưng batch chuyển đổi phụ thuộc trạng thái business freeze, khiến lịch kế hoạch không thực tế; nhóm cần mô hình critical path.
Một tổ chức muốn chuyển từ ECC sang SAP S/4HANA nhưng chưa rõ mục tiêu thay thế hay giữ quy trình hiện tại, khiến các phòng ban tranh luận về scope; nhóm cần xác định strategy và business case.
Một chương trình chuyển đổi S/4HANA chọn brownfield chỉ vì muốn nhanh, trong khi hệ thống ECC có nhiều tùy biến và dữ liệu lỗi thời; đội dự án cần đánh giá debt và mục tiêu chuẩn hóa.
Một doanh nghiệp nghiêng về greenfield để thiết kế quy trình mới nhưng chưa tính chi phí chuyển master data và lịch sử, khiến dự toán quá thấp; nhóm cần xây tiêu chí đánh giá phương án.
Một tập đoàn có nhiều hệ thống ECC cần đưa về một S/4HANA chung nhưng các chart of accounts và company code không thống nhất; nhóm cần đánh giá phạm vi consolidation.
Một dự án bước Discover theo SAP Activate đã chốt slide kiến trúc nhưng chưa có business owner hay chỉ số thành công, khiến quyết định đầu tư thiếu căn cứ; nhóm cần hoàn thiện mục tiêu.
Một đội bước Prepare đã đặt lịch triển khai nhưng thiếu governance, môi trường và kế hoạch nhân sự, khiến mỗi nhóm tự vận hành rời rạc; nhóm cần xây nền tảng điều phối dự án.
Một workshop Explore được tổ chức như buổi yêu cầu tùy biến tự do mà không đánh giá quy trình chuẩn S/4HANA, khiến backlog tùy biến tăng; nhóm cần tổ chức fit-to-standard.
Một phòng tài chính yêu cầu sao chép đúng mọi màn hình ECC sang S/4HANA, trong khi thiết kế chuẩn đã thay đổi quy trình; đội dự án cần phân biệt gap nghiệp vụ với thói quen sử dụng.
Một backlog fit-to-standard chứa hàng trăm gap nhưng không có phân loại bắt buộc pháp lý, khác biệt cạnh tranh và sở thích cá nhân, khiến scope phình; nhóm cần thiết kế cơ chế ưu tiên.
Một dự án giai đoạn Realize có nhiều custom development nhưng tiêu chí nghiệm thu chỉ dựa trên unit test của developer, khiến quy trình liên phòng ban chưa được kiểm chứng; nhóm cần dựng test strategy.
Một nhóm chuẩn bị chuyển đổi hệ thống nhưng chưa chạy SAP Readiness Check nên phát hiện yêu cầu hạ tầng và tính năng không tương thích quá muộn; đội dự án cần lập kế hoạch kiểm tra sớm.
Một lần đánh giá Simplification Items phát hiện quy trình ECC dùng cấu hình không còn tương thích trực tiếp với S/4HANA, nhưng chủ quy trình chưa nhận nhiệm vụ chuyển đổi; nhóm cần quản trị remediation.
Một dự án có nhiều đoạn custom ABAP phụ thuộc bảng cũ, nhưng kế hoạch chỉ kiểm thử chương trình ở production clone sau cutover; nhóm cần xây custom code assessment và ATC remediation.
Một hệ thống ECC có nhiều add-on từ nhà cung cấp ngoài chưa chứng minh tương thích với S/4HANA, nhưng nhóm kỹ thuật muốn giữ nguyên toàn bộ; đội dự án cần xác định lộ trình hỗ trợ.
Một công ty dự định dùng SUM với DMO để chuyển database và nâng ứng dụng cùng đợt, nhưng chưa đo thời gian chuyển dữ liệu theo dung lượng thật; nhóm cần đánh giá rehearsal và cutover.
Một đợt chuyển đổi thử dùng hệ thống nhỏ hơn production nhiều lần, khiến downtime thực tế vượt ước lượng dù mọi bước thành công; đội dự án cần thiết kế phép ngoại suy có bằng chứng.
Một tổ chức muốn giữ lịch sử kế toán trong S/4HANA nhưng dữ liệu ECC chưa có owner và chưa được làm sạch, khiến khối lượng chuyển đổi tăng; nhóm cần lập chính sách migration.
Một bảng master data nhà cung cấp có nhiều mã trùng và thông tin ngân hàng không nhất quán trước chuyển đổi Business Partner, khiến nghiệp vụ thanh toán gặp rủi ro; nhóm cần chuẩn hóa dữ liệu.
Một đội chuyển customer/vendor sang Business Partner trong S/4HANA nhưng vai trò và numbering không được mapping rõ, khiến giao diện ngoài không nhận diện đúng đối tượng; nhóm cần thiết kế mapping.
Một hệ thống có nhiều mã vật tư với đơn vị tính khác nhau giữa các nhà máy, nhưng dữ liệu kiểm thử chuyển đổi chỉ kiểm tra số record; nhóm cần xây bộ kiểm tra ngữ nghĩa.
Một dự án dữ liệu chọn full extract vào cuối tuần rồi nhận thay đổi nghiệp vụ đến phút cutover, nhưng chưa có delta reconciliation; nhóm cần tổ chức freeze và capture dữ liệu phát sinh.
Một rehearsal chuyển đổi đã nạp đủ dòng chứng từ nhưng tổng nợ phải trả lệch so với ECC do currency và thời điểm chốt khác nhau; nhóm cần thiết kế financial reconciliation đa cấp.
Một đội kiểm thử chỉ so số dòng master data sau migration, còn các liên kết nghiệp vụ giữa tài liệu và đối tượng chủ bị mất, khiến test giao dịch lỗi; nhóm cần thiết kế referential checks.
Một tổ chức có nhiều interface IDoc và RFC nhưng kế hoạch S/4HANA tập trung vào chuyển dữ liệu lõi, khiến đối tác không thể gửi đơn sau go-live; nhóm cần lập inventory tích hợp.
Một hệ thống tích hợp dùng tên trường và mã lỗi phụ thuộc ECC, nhưng tài liệu mapping chưa cập nhật khi chuyển sang S/4HANA; nhóm cần thiết kế contract testing cho interface.
Một nhóm triển khai Fiori nhưng không xác định business roles và catalog trước UAT, khiến người thử có thể đăng nhập nhưng không thấy ứng dụng đúng; nhóm cần tích hợp thiết kế quyền.
Một chương trình chuyển đổi S/4HANA có sơ đồ tổ chức mới nhưng dữ liệu tổ chức cũ chưa có quy tắc mapping, khiến kế toán theo cost center khó so sánh; nhóm cần thống nhất business mapping.
Một doanh nghiệp muốn báo cáo S/4HANA gần realtime nhưng hạ tầng nguồn mới chưa được sizing cho các truy vấn phân tích đồng thời, khiến giao dịch chậm; nhóm cần đánh giá capacity.
Một dự án xây chiến lược testing mà không có dữ liệu UAT đại diện cho cuối kỳ, hoàn trả và ngoại lệ, khiến nhiều lỗi chỉ xuất hiện sau cutover; nhóm cần thiết kế kịch bản end-to-end.
Một nhóm chỉ kiểm thử happy path đặt hàng rồi lập hóa đơn, nhưng quy trình hoàn trả, hủy và bút toán điều chỉnh chưa được chạy trước go-live; nhóm cần mở rộng coverage nghiệp vụ.
Một cutover plan chứa tên tác vụ nhưng không ghi người sở hữu, phụ thuộc, thời lượng và bằng chứng hoàn tất, khiến điều phối ngày chuyển đổi bị động; nhóm cần hoàn thiện runbook cutover.
Một hệ thống quyết định go-live dù còn lỗi giao dịch tài chính trọng yếu chưa giải quyết, vì tiến độ dự án đã công bố, khiến rủi ro đóng sổ; nhóm cần xác định tiêu chí no-go.
Một cuộc diễn tập cutover không thử tình huống rollback khi hệ thống mới đã nhận giao dịch, khiến kế hoạch quay lại ECC không thực tế; nhóm cần thiết kế điểm không thể đảo ngược.
Một nhóm chuyển S/4HANA vào kỳ nghỉ lễ để giảm tải nhưng các chuyên gia nghiệp vụ chủ chốt không có mặt, khiến tình huống khẩn thiếu người quyết định; nhóm cần tổ chức trực và escalation.
Một phương án giảm downtime dự kiến tắt mọi interface nhưng bộ phận vận hành kho cần cập nhật giao hàng liên tục, khiến phải chọn phương pháp giữ hàng đợi; nhóm cần thiết kế nghiệp vụ chuyển tiếp.
Một dự án triển khai S/4HANA chọn ngày go-live sát cuối kỳ kế toán, khiến rủi ro chốt sổ tăng nhưng lịch doanh nghiệp khó đổi; nhóm cần phân tích phương án thời điểm và kiểm soát.
Một cuộc chuyển đổi S/4HANA phải đồng thời thay đổi hệ thống phụ trách in hóa đơn và trao đổi ngân hàng, khiến các mốc tích hợp đan xen; nhóm cần lập cutover dependency graph.
Một nhóm hoàn thành kiểm thử hệ thống nhưng người dùng cuối chưa được huấn luyện luồng Fiori và quy trình phê duyệt mới, khiến số ticket tăng mạnh sau triển khai; nhóm cần tổ chức enablement.
Một go-live S/4HANA đã lên lịch nhưng chưa có tài liệu SOP cho helpdesk và on-call, khiến sự cố đầu tiên chuyển vòng qua nhiều team; nhóm cần thiết kế support model sẵn sàng.
Một chương trình triển khai có nhiều nhà thầu sở hữu các interface khác nhau, nhưng war room không có danh bạ và quy tắc phối hợp; nhóm cần hoàn thiện RACI và escalation matrix.
Một hệ thống S/4HANA sau go-live có nhiều lỗi không nghiêm trọng được mở riêng lẻ, khiến số ticket tăng đột biến mà không thấy nguyên nhân chung; nhóm hypercare cần tổ chức triage.
Một nhóm support nhận hàng loạt ticket không mở được ứng dụng Fiori và định cấp quyền cao cho mọi user, nhưng lỗi có thể đến từ backend hoặc catalog; nhóm cần phân loại nguyên nhân.
Một giao dịch mua hàng trên S/4HANA trả lỗi chỉ với một nhóm vendor vừa migrate, trong khi dữ liệu chưa được đối chiếu vai trò Business Partner; nhóm hỗ trợ cần kiểm tra nguồn lỗi.
Một batch thanh toán đầu tiên sau go-live thất bại do định dạng file ngân hàng không đúng, khiến kế hoạch trả lương có nguy cơ chậm; đội hypercare cần ưu tiên xử lý theo tác động.
Một chuỗi báo cáo tài chính sau triển khai cho số liệu khác ECC ở một số cost center, dù tổng company code khớp; nhóm hỗ trợ cần xây đối chiếu theo grain và mapping.
Một hệ thống có hiệu năng giảm sau go-live do số người dùng và số job cùng tăng, nhưng sizing trước đó chỉ đo ở QAS ít tải; nhóm Basis cần thu thập baseline mới và giải quyết bottleneck.
Một tổ chức muốn kết thúc hypercare sau hai tuần dù số ticket lỗi nghiêm trọng chưa giảm và backup DR chưa diễn tập, khiến vận hành chưa sẵn sàng; nhóm cần thiết kế tiêu chí exit.
Một đội hỗ trợ đang khắc phục mỗi lỗi S/4HANA trực tiếp trên production mà không có change control, khiến cấu hình trôi khỏi DEV; nhóm cần xây kỷ luật sửa lỗi trong hypercare.
Một tình huống go-live phát hiện sai phân quyền ảnh hưởng nhiều phòng ban, nhưng nhóm muốn bật SAP_ALL tạm thời cho người dùng để cứu tiến độ; đội vận hành cần đánh giá kiểm soát thay thế.
Một bản hotfix sau go-live giải quyết lỗi FI nhưng vô tình ảnh hưởng SD, vì không có regression test liên phòng ban; nhóm cần tổ chức smoke test tối thiểu trước transport.
Một nhóm vận hành muốn giao hệ thống cho đội BAU nhưng không có hồ sơ cấu hình HANA replication, backup và tài khoản kỹ thuật, khiến rủi ro phụ thuộc nhà thầu; nhóm cần thiết kế handover.
Một hệ thống SAP mới chưa thống nhất giờ chốt dữ liệu, nên người dùng báo báo cáo trước và sau batch có kết quả khác; đội hypercare cần xây thông báo lịch xử lý và SLA.
Một tập đoàn có nhiều site cùng dùng S/4HANA, nhưng đội support chỉ theo dõi tình trạng instance mà không theo dõi luồng đơn hàng tới giao hàng; nhóm cần xây business process monitoring.
Một cảnh báo nghiêm trọng xảy ra sau chuyển đổi nhưng chỉ gửi email tới nhân viên đã nghỉ dự án, khiến phản ứng chậm; đội vận hành cần kiểm tra on-call routing và quyền owner.
Một hệ thống SAP có incident lặp lại sau mỗi lần bảo trì dù có runbook, nhưng không có post-incident review hoặc problem record; nhóm vận hành cần thiết kế quản trị nguyên nhân gốc.
Một đội SAP Basis đo SLA bằng uptime hệ điều hành nhưng không xét downtime giao dịch trọng yếu và batch kế toán, khiến số liệu cam kết thiếu thực tế; nhóm cần định nghĩa SLI theo nghiệp vụ.
Một quy trình xử lý incident yêu cầu phân loại P1 theo ảnh hưởng, nhưng helpdesk luôn gắn P1 cho mọi lỗi in giấy, khiến on-call quá tải; nhóm cần xây ma trận mức độ ưu tiên.
Một đợt bảo trì cuối tuần đã có thông báo nhưng người dùng không biết những giao dịch nào bị ảnh hưởng, khiến họ tiếp tục gửi dữ liệu trong giờ khóa; nhóm cần thiết kế truyền thông maintenance.
Một dashboard giám sát SAP có hàng trăm alert không phân mức độ, khiến nhóm vận hành bỏ lỡ cảnh báo HANA log volume sắp đầy; đội Basis cần rà noise và nguyên tắc ưu tiên.
Một chương trình capacity review mỗi quý chỉ dựa vào CPU trung bình, trong khi sử dụng memory và storage tăng mạnh theo batch; nhóm cần thiết kế dự báo nhiều tài nguyên và tải cực đại.
Một tổ chức mở rộng thêm nhà máy sử dụng SAP nhưng hệ thống hiện tại chưa có headroom cho peak batch và giao dịch đồng thời, khiến go-live mới có nguy cơ chậm; nhóm cần capacity planning.
Một thay đổi tham số ứng dụng được thực hiện sau incident nhưng không có success criterion, khiến người vận hành không biết có nên giữ cấu hình mới; nhóm cần thiết kế phép đo trước và sau.
Một SAP landscape có bản sao DR nhưng không có diễn tập failback sau khi chạy trên site dự phòng, khiến kế hoạch chuyển trở lại chưa được chứng minh; nhóm cần tổ chức test toàn chu kỳ.
Một quy trình restore chỉ có DBA nắm rõ và không được lưu trong runbook, khiến khi người đó nghỉ phép không ai đáp ứng RTO; nhóm vận hành cần chuẩn hóa thao tác và diễn tập.
Một công ty tích hợp SAP với dịch vụ cloud ngoài qua certificate nhưng các chứng thư hết hạn ở các ngày khác nhau, khiến sự cố lặp lại; nhóm cần xây inventory và lịch rotation tập trung.
Một tổ chức muốn đưa SAP workload lên hạ tầng cloud nhưng chưa rõ trách nhiệm backup, hệ điều hành, ứng dụng và HANA thuộc nhà cung cấp hay nội bộ; nhóm cần lập ma trận shared responsibility.
Một đội bảo mật phát hiện cấu hình mạng cho phép truy cập trực tiếp database HANA từ nhiều subnet người dùng, dù chỉ application server cần kết nối; nhóm vận hành cần rà phân vùng mạng.
Một quy trình rà vulnerability phát hiện lỗ hổng tại kernel và các thư viện nền nhưng không có mapping giữa package OS với instance SAP bị ảnh hưởng; nhóm cần thiết kế inventory phụ thuộc.
Một hệ thống SAP cũ chứa nhiều tài khoản tích hợp không có owner và không đăng nhập tương tác, khiến chiến dịch đổi credential có nguy cơ gây outage; nhóm cần rà owner và kiểm thử sử dụng.
Một tổ chức muốn giảm chi phí vận hành nhưng đề nghị tắt môi trường QAS vào cuối tuần dù có chạy test batch tự động, khiến số liệu tiết kiệm có thể không phản ánh rủi ro; nhóm cần đánh giá.
Một đội vận hành chỉ lưu log hệ thống vài ngày vì thiếu dung lượng, nhưng chính sách kiểm toán yêu cầu truy vết nhiều tháng; nhóm cần thiết kế retention có thể tìm kiếm và bảo vệ truy cập.
Một nhà cung cấp bàn giao tài liệu SAP Basis dưới dạng screenshot mà không có lệnh kiểm tra hoặc expected outcome, khiến đội mới khó thực hiện bảo trì; nhóm cần thiết kế runbook xác minh.
Một tổ chức muốn chuẩn hóa thay đổi SAP giữa nhiều quốc gia nhưng mỗi site dùng lịch fiscal và giờ cao điểm khác nhau, khiến cùng maintenance window không phù hợp; nhóm cần thiết kế chính sách khu vực.
Một hệ thống SAP có đường vận chuyển và quyền PROD đã chuẩn hóa nhưng mỗi lần khắc phục sự cố đều bị bỏ qua trong tình huống khẩn cấp; nhóm cần thiết kế quy trình emergency change có kiểm toán.
Một đợt chuyển đổi SAP S/4HANA được coi thành công vì đã hoàn tất cutover, nhưng KPI thời gian xử lý đơn và tỷ lệ lỗi hậu triển khai giảm; nhóm cần xây cách đo giá trị sau go-live.