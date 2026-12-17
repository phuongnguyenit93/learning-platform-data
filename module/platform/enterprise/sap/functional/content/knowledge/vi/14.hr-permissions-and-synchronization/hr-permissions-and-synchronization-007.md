# Xử lý thiếu mã danh mục, sai hiệu lực, thiếu assignment hoặc trùng hồ sơ rồi xác nhận kết quả gửi lại

## 1. Mục tiêu của xử lý lỗi

Một lỗi đồng bộ nhân sự không kết thúc khi màn hình hết đỏ. Nó kết thúc khi nguyên nhân được sửa đúng nơi, kết quả tại đích đáp ứng nghiệp vụ và việc xử lý lại không tạo thêm người, phân công, chi phí hoặc khoản chi.

Bài thuộc chương **Quyền và đồng bộ HR** của SAP Functional. Trọng tâm là bốn nhóm lỗi: thiếu mã danh mục, sai hiệu lực, thiếu assignment và trùng hồ sơ. Người học cần nối thông báo kỹ thuật với dữ liệu nguồn, dữ liệu đã nhận, phần đã áp dụng và kết quả payroll/FI/CO liên quan.

Sau bài, người học cần:

- Phân loại lỗi dựa trên bằng chứng thay vì bấm gửi lại nhiều lần.
- Xác định phải sửa nguồn, mapping, danh mục hay dữ liệu liên hệ định danh.
- Phân biệt gửi lại từ nguồn, xử lý lại request đã có và sửa đổi nghiệp vụ.
- Kiểm kết quả đã có tại đích trước retry.
- Xác minh khoảng ngày, số người, assignment và tác động tiền sau xử lý.
- Giữ chặn nghiệp vụ và quyền truy cập đúng cho đến khi đủ xác nhận.

Ca chính là **HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm**, mã ngữ cảnh **nhan-su-tien-luong**. Công ty giả lập NS01, giờ Việt Nam, tiền VND; các mức tiền và cách hạch toán chỉ phục vụ kiểm thử. Bỏ qua thuế, bảo hiểm và các khoản ngoài đề. Không dùng hồ sơ, tài khoản hay thông tin ngân hàng thật.

HR-07 cung cấp trực tiếp nhánh thiếu CC-B và ngoại lệ MAP-07. Các nhánh sai ngày, thiếu assignment hoặc tạo trùng trong bài là **nhánh kiểm lỗi riêng trên bản sao**, chỉ thay điều kiện được nêu. Không cộng các nhánh với nhau hoặc trình bày chúng như sự cố đã xảy ra đồng thời trong ca chính.

## 2. Đọc một lỗi qua bốn lớp dữ liệu

### 2.1. Chuỗi cần lần theo

~~~text
Dữ liệu nghiệp vụ được duyệt tại nguồn
    → dữ liệu được chọn và biến đổi để truyền
    → request/thông điệp đã nhận tại đích
    → dữ liệu thực đã được áp dụng
    → quy trình tiếp theo sử dụng dữ liệu
~~~

Một trường có ở nguồn chưa chứng minh có trong request. Có trong request chưa chứng minh mapping đã ghi vào đối tượng đích. Person đã tồn tại chưa chứng minh organizational assignment hoàn tất. Payroll có số tiền chưa chứng minh cost center đúng.

### 2.2. Bảng xác định điểm sai đầu tiên

| So sánh | Câu hỏi |
|---|---|
| Quyết định ↔ dữ liệu nguồn | Người, giá trị và hiệu lực đã nhập đúng chưa? |
| Nguồn ↔ request | Có bị lọc mất trường, khoảng ngày hoặc đối tượng không? |
| Request ↔ mapping | Mã, kiểu dữ liệu và giá trị có được hiểu đúng không? |
| Mapping ↔ dữ liệu đích | Đã ghi hay còn staging/lỗi/đang xử lý? |
| Đích ↔ quy trình | Công/payroll/quyền có dùng đúng bản dữ liệu không? |
| Trước ↔ sau retry | Có tăng bản ghi hoặc tác động ngoài mong đợi không? |

Kết luận nguyên nhân cần chỉ ra điểm sai đầu tiên có bằng chứng. Ví dụ “DC-07 không vào B” là hiện tượng; “request có CC-B nhưng danh mục đích chưa có CC-B” là nguyên nhân được xác nhận theo nhánh MAP-07.

### 2.3. Đừng nhầm thông báo cuối với nguyên nhân gốc

Một lỗi assignment có thể do cost center chưa có; một lỗi payroll có thể đến từ assignment chưa hoàn tất; một dòng “employee failed” có thể bao gồm một trường bắt buộc không được map.

Cần đọc chi tiết lỗi và các lỗi liên quan cùng người/request. Không sửa thông báo sau cùng bằng cách xóa quan hệ hoặc dùng giá trị mặc định không được phê duyệt.

## 3. Chọn đúng công cụ theo phương án triển khai

### 3.1. Xác nhận phạm vi hệ thống

Trước thao tác, ghi sản phẩm, release, add-on tích hợp, hệ nguồn/đích, target system và replication content type. Không dùng một chương trình cũ vì tên trông tương tự.

Với ECS4HCM, SAP có staging cho employee data bao gồm organizational assignments. Quy trình inbound lưu request, chương trình xử lý cập nhật dữ liệu và sau đó gửi confirmation tương ứng. [SAP Help — Employee Data Replication Process Flow](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/process-flow-of-employee-data-replication-from-employee-central?locale=en-US&state=PRODUCTION&version=2605)

Trong một hệ khác dùng PA_SE_IN, ECP hoặc HRIS ngoài SAP, phải chọn hướng dẫn tương ứng. HR-07 chưa chỉ định những công nghệ này; bài dùng chúng như ví dụ công cụ, giữ yêu cầu nghiệp vụ không phụ thuộc một transaction duy nhất.

### 3.2. Các tầng monitor có vai trò khác nhau

SAP liệt kê công cụ như Data Replication Monitor ở EC, middleware monitoring, application log và request viewer ở S/4HANA cho các tầng khác nhau. [SAP Help — Monitoring Tools for Data Replication](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EC_S4_HCM_INTEGRATION/ff6b495d894a4685accf7e4bfa75da1b/a754f7ac3ef84264b1cf89a0dfe4ef01.html)

| Công cụ/lớp | Giúp xác minh | Chưa đủ để kết luận |
|---|---|---|
| Monitor nguồn/EC | Trạng thái và confirmation theo target/content | Tất cả dữ liệu đích đúng |
| Middleware | Thông điệp được xử lý/chuyển tới đâu | Nghiệp vụ đích đã sử dụng đúng |
| Application log | Lỗi khi nhận/lưu/xử lý | Giá trị cuối đã khớp quyết định |
| Staging viewer | Request, payload, mapping và xử lý theo khả năng | Payroll/FI/CO chắc chắn đúng |
| Màn hình/báo cáo dữ liệu đích | Giá trị và khoảng hiệu lực thực | Không có tác động lặp ở quy trình khác |

Không lấy trạng thái Successful của master data để suy time pay components hoặc planned working time cũng đã hoàn tất. Ghi đúng target và content type trên bằng chứng.

### 3.3. Request mới nhất chưa phải toàn bộ lịch sử

Trong ECS4HCM, viewer có thể cho xem key mapping, log và các request của người được chọn ngoài request mới nhất. SAP nêu một ví dụ: request mới nhất Failed nhưng các request trước Successful. [SAP Help — Viewing Detailed Employee Replication Requests](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/viewing-detailed-information-for-employee-replication-requests)

Điều này quan trọng trước retry: có thể person đã được tạo ở lần trước dù màn hình hiện Failed. Không tạo người mới chỉ vì nhìn một dòng lỗi mới nhất.

Ghi ít nhất:

~~~text
Nhân viên nguồn và instance
Khóa đích hiện có
Request liên quan và thời điểm
Trạng thái nhận/xử lý
Phần dữ liệu đã áp dụng
Lỗi còn tồn tại
Các request trước có kết quả khác
~~~

### 3.4. Quyền phân tích không đồng nghĩa quyền sửa mọi dữ liệu

Người xem payload/log có thể đọc dữ liệu nhạy cảm. Dùng quyền đã giao và chỉ lưu phần cần cho lỗi; không tải toàn bộ hồ sơ hoặc payroll cluster để gửi ticket.

SAP cung cấp vai trò mẫu và các quyền riêng cho phân tích/xử lý request. Khi áp dụng, điều chỉnh theo nhiệm vụ; không gán quyền rộng chỉ để công cụ hiện đủ tab. Nếu thiếu quyền xem một phần, ghi giới hạn và chuyển người có trách nhiệm cung cấp bằng chứng.

## 4. Tiếp nhận lỗi và giữ kiểm soát nghiệp vụ

### 4.1. Hồ sơ sự cố tối thiểu

~~~text
Mã ngoại lệ:
Môi trường và sản phẩm/release:
Nguồn / đích / target system:
Loại nội dung:
Khóa nghiệp vụ và người/assignment:
Giá trị mong đợi:
Giá trị quan sát:
Ngày hiệu lực:
Timestamp và timezone:
Request/message/correlation ID:
Thông báo lỗi:
Dữ liệu đã có ở đích:
Bước nghiệp vụ đang bị chặn:
Người phụ trách từng phần:
Hướng xử lý dự kiến:
Kết quả gửi lại/xử lý lại:
Xác nhận hoàn tất:
~~~

Không tự tạo một mã lỗi SAP để điền vào biểu mẫu. MAP-07 là mã ngoại lệ nghiệp vụ của HR-07; giữ thêm mã kỹ thuật thật nếu có trong môi trường.

### 4.2. Phân loại tạm thời và xác nhận nguyên nhân

| Nhóm giả thuyết | Bằng chứng cần |
|---|---|
| Thiếu danh mục | Khóa tham chiếu nguồn/request và tra đích đúng ngày |
| Sai hiệu lực | So quyết định, source slice, request và target slice |
| Thiếu assignment | Người có, quan hệ hoặc trường tổ chức chưa đủ |
| Trùng hồ sơ | Quan hệ nguồn–đích, các khóa người/employment và lịch sử |
| Lỗi tạm thời | Lock, trạng thái payroll hoặc điều kiện kỹ thuật được log xác nhận |
| Mapping/cấu hình | Request đúng nhưng field/code không được ghi đúng |
| Quyền | Dữ liệu đúng, hành động bị từ chối do scope/quyền |
| Chọn dữ liệu | Bộ lọc thời gian/population bỏ phần cần dùng |

Không gọi lỗi “tạm” chỉ vì muốn retry. Mã danh mục thiếu sẽ không xuất hiện chỉ nhờ gửi cùng request nhiều lần nếu không có xử lý phụ thuộc.

### 4.3. Giữ chặn đúng phạm vi

Theo HR-07, khi MAP-07 còn lỗi phải chặn chốt lương **NV-07**. Không được tự gán toàn bộ tháng về CC-A.

Cần kiểm cơ chế chặn thật của môi trường. Một comment trong ticket không tự ngăn ứng dụng chốt; nếu dùng kiểm soát vận hành thay cho validation tự động, phải ghi rõ cách thực thi và bằng chứng.

Đừng làm record lỗi biến mất khỏi completeness report bằng cách chỉ lọc Successful. Tập chưa hoàn tất phải có người phụ trách và trạng thái rõ.

### 4.4. Trước khi sửa, xác định tác động đã có

Kiểm bốn câu hỏi:

1. Person/employment đã được tạo chưa?
2. Assignment đã có một phần hay chỉ chưa cập nhật?
3. Công, payroll hoặc posting nào đã dùng dữ liệu này?
4. Một khoản chi hoặc thông báo đã được xử lý chưa?

Nếu đã có hậu quả kế toán hoặc thanh toán, sửa master đơn thuần không tự đảo lịch sử. Cần kế hoạch correction/reversal/hồi tố theo quy trình có thẩm quyền. Không chạy lại nguồn rồi kỳ vọng mọi kết quả cũ tự trở thành đúng.

## 5. Lỗi thiếu mã danh mục

### 5.1. Bốn khả năng cần tách

| Quan sát | Nguyên nhân cần kiểm |
|---|---|
| Nguồn có CC-B, đích không có | Luồng danh mục chưa chọn/truyền/áp dụng |
| Đích có “B” nhưng request dùng CC-B khác | Khóa/mapping không tương ứng |
| Đích có mã, hiệu lực bắt đầu sau ngày dùng | Thiếu bao phủ thời gian |
| Đích có đúng mã/ngày nhưng vẫn lỗi | Trạng thái, ngữ cảnh, quan hệ phụ thuộc hoặc field khác |

Tên mô tả giống nhau chưa đủ. Cần khóa, hệ nguồn, phạm vi công ty/controlling area khi áp dụng và effective date.

### 5.2. Sửa tại nguồn hoặc lớp gây sai

- Nếu master nghiệp vụ chưa được tạo/duyệt, chủ dữ liệu xử lý theo quy trình.
- Nếu master đúng nhưng chưa phân phối, sửa luồng/chọn dữ liệu và truyền lại danh mục.
- Nếu mapping sai, sửa mapping đúng phạm vi rồi kiểm giá trị đích.
- Nếu bị thiếu quyền đọc, xác minh bằng tài khoản đúng trước khi kết luận không có.
- Nếu target sai, chọn lại đúng hệ nhận thay vì tạo thêm danh mục nhầm nơi.

Không tạo một CC-B cục bộ có thuộc tính khác rồi để luồng chuẩn ghi đè sau. Không sửa assignment sang một mã sẵn có gần giống để vượt lỗi.

### 5.3. HR-07: MAP-07

Nhánh chính đã cho:

~~~text
DC-07 được nhận tại đích
CC-B chưa có
→ ghi MAP-07
→ chặn chốt lương NV-07
→ không tự gán toàn tháng CC-A
~~~

Các dữ kiện phải giữ:

| Nội dung | Giá trị |
|---|---|
| Người | NV-07 |
| Quyết định hire | TD-07, vào làm 01/07/2026 |
| Login | U-07 |
| Quyết định điều chuyển | DC-07 |
| Duyệt | 13/07 |
| Hiệu lực | 00:00 ngày 16/07 |
| A | 01/07–15/07, CC-A, QL-A |
| B | 16/07–31/08, CC-B, QL-B |

Đề chưa cung cấp ngày validity của master CC-B, app ID hay integration package. Khi thực hành, kiểm chúng ở môi trường; không bịa thêm làm chứng cứ.

### 5.4. Trình tự khắc phục MAP-07

1. Lưu lỗi và trạng thái chặn.
2. Kiểm DC-07 nguồn đúng nội dung.
3. Đồng bộ CC-B qua luồng được triển khai.
4. Kiểm CC-B đã được áp dụng ở đúng đích, đúng khóa/ngữ cảnh/hiệu lực cần dùng.
5. Gửi bù DC-07 theo yêu cầu ca.
6. Xử lý request nếu mô hình đích tách tiếp nhận và áp dụng.
7. Đọc cả hai khoảng A/B của cùng NV-07.
8. Đối chiếu công/payroll và trách nhiệm chi phí.
9. HR và kế toán ký xác nhận.
10. Chỉ sau đủ điều kiện mới bỏ chặn.

Đề không cho thời điểm gửi bù cụ thể. Ghi timestamp thật của lần thực hành; không đổi hiệu lực DC-07 thành thời điểm đó.

### 5.5. Xác nhận phụ thuộc đã đúng

Một biên bản chỉ ghi “đã tạo CC-B” còn thiếu. Cần chứng minh assignment dùng được nó tại ngày 16/07 và các ngày liên quan trong khoảng B.

Sau sửa:

- Một NV-07, không person mới.
- Khoảng A kết thúc 15/07.
- Khoảng B bắt đầu 16/07.
- CC-B đúng ở phần B.
- Không có fallback về CC-A.
- Không có assignment B thứ hai do gửi bù.
- Trạng thái chặn chỉ được bỏ sau chữ ký HR/kế toán.

## 6. Lỗi sai hiệu lực

### 6.1. Phân biệt ngày nghiệp vụ và ngày xử lý

| Mốc HR-07 | Ý nghĩa |
|---|---|
| 13/07 | Ngày DC-07 được duyệt |
| 16/07 lúc 00:00 | Ngày giờ điều chuyển bắt đầu |
| Thời điểm gửi/nhận | Dấu vết lần tích hợp, đọc từ log |
| 18:00 ngày 31/07 | Chốt đầu vào công lần đầu |
| 14/07 | Ngày làm thêm gốc của OT-07 |
| 06/08 | Ngày HR duyệt bổ sung/hạch toán chênh theo ca |

Không lấy ngày duyệt 13/07 hoặc ngày gửi bù làm ngày B bắt đầu. Không đổi ngày công OT-07 thành ngày xử lý chỉ vì dữ liệu hiện tại thuộc B.

### 6.2. Các nhánh lỗi trên bản sao

Các nhánh sau độc lập với MAP-07 đã sửa:

| Nhánh | Dữ liệu cố ý sai | Kết quả cần phát hiện |
|---|---|---|
| Hiệu lực sớm | B bắt đầu 13/07 | Chuyển trách nhiệm sớm ba ngày |
| Hở khoảng | A hết 14/07, B từ 16/07 | Ngày 15/07 không có phân công theo ca |
| Chồng khoảng | A hết 16/07, B từ 16/07 | Hai khoảng cùng bao gồm ngày 16/07 |
| Mất lịch sử | Chỉ giữ B hiện tại | Không đủ A để giải thích công 14/07 |
| Ngày gửi thay hiệu lực | B bắt đầu ngày retry | Không phản ánh DC-07 |

Không chọn cả năm lỗi rồi cộng ảnh hưởng tiền. Mỗi ca có điều kiện ban đầu và kết quả riêng để biết thay đổi nào gây sai.

### 6.3. So sánh qua từng tầng

~~~text
DC-07 đúng ngày?
    → source slice đúng?
    → request chứa đủ ngày?
    → mapping có đổi định dạng/ý nghĩa?
    → target áp dụng slice đúng?
    → payroll chọn lịch sử đúng?
~~~

Nếu source sai, HR sửa theo quy trình. Nếu request đúng nhưng target sai, điều tra mapping/processing. Nếu target đúng nhưng báo cáo chỉ xem hôm nay, điều tra điều kiện chọn thay vì sửa hồ sơ đúng.

Khi giao diện dùng “đến hết ngày”, A đến 15/07 và B từ 16/07 là liên tiếp. Nếu kỹ thuật dùng end-exclusive, phải biểu diễn tương đương. Không dùng một quy tắc trừ một ngày cho mọi trường.

### 6.4. Sửa ngày đã gây kết quả downstream

Trước thay đổi:

- Xác định bảng công, kết quả lương hoặc posting đã dùng khoảng sai.
- Ghi kết quả cũ và phạm vi cần tính lại.
- Xác định người duyệt correction/hồi tố.
- Sửa nguồn hoặc mapping gây sai.
- Chạy lại đúng phần được hỗ trợ.
- Đối chiếu chênh lệch và phân bố; không xóa bằng chứng cũ.

Không sửa trực tiếp L-07 đã khóa trong HR-07. Nếu OT-07 bổ sung, dùng RET-07 chênh lệch theo đề. Các cơ chế payroll cụ thể phụ thuộc môi trường.

### 6.5. Timestamp và timezone

Mọi log dùng để so mốc phải có timezone. Với HR-07, 00:00 ngày 16/07 giờ Việt Nam tương ứng 17:00 ngày 15/07 UTC. Điều đó không làm ngày hiệu lực nghiệp vụ trở thành 15/07.

Nếu một trường chỉ là date, đọc ngữ nghĩa API trước khi áp chuyển đổi timestamp. Khi chứng minh lỗi, giữ cả giá trị gốc và cách diễn giải; không sửa source chỉ vì UI và log hiển thị khác múi giờ.


## 7. Lỗi thiếu assignment

### 7.1. “Có nhân viên” chưa có nghĩa mọi quan hệ đều hoàn tất

Assignment trong trao đổi dự án có thể chỉ quan hệ việc làm, phân công tổ chức, gán position, cost center hoặc một cấu trúc khác. Phải ghi rõ đối tượng kỹ thuật và ý nghĩa nghiệp vụ đang kiểm, không dùng một từ cho tất cả.

Trong HR-07, hai khóa NV-07/A và NV-07/B là hai bản ghi phân công theo thời gian của **một nhân viên**. Đề không yêu cầu tạo employment mới cho điều chuyển nội bộ A/B cùng NS01.

Các hiện tượng cần phân biệt:

| Hiện tượng | Bằng chứng phải lấy |
|---|---|
| Chưa có người ở đích | Key mapping, kết quả hire/replication và lỗi tạo người |
| Có người nhưng chưa có phần B | Lịch sử phân công và request DC-07 |
| Có B nhưng thiếu CC-B | Trường/mapping cost center và danh mục đích |
| Có B nhưng người quản lý chưa liên hệ | Khóa quản lý, quan hệ và phụ thuộc |
| Có đủ lịch sử nhưng báo cáo không hiện | Bộ lọc ngày, quyền và cách chọn dữ liệu |
| Có assignment tại HR nhưng payroll chưa dùng | Dữ liệu nhận và kết quả payroll tương ứng |

Không kết luận “nhân viên chưa có” chỉ vì một ứng dụng công việc chưa cho thao tác B. Nhánh INC-07 của ca là thiếu phạm vi quyền B dù app vẫn hiển thị, cần xử lý khác lỗi assignment.

### 7.2. Kiểm ở cấp người và cấp quan hệ

Một hồ sơ đối chiếu nên có hai phần:

~~~text
Người:
  khóa nguồn / instance
  khóa người đích
  employment/PERNR phù hợp phương án
  trạng thái hiện có

Phân công:
  quyết định và phiên bản
  ngày bắt đầu / kết thúc
  đơn vị và cost center
  quản lý/người duyệt liên quan
  trạng thái nhận / áp dụng
~~~

Mã NV-07 không tự chứng minh đúng PERNR ở hệ nhận. Trong một landscape nhiều EC instance, cùng external ID có thể cần kết hợp instance để xác định đúng người; công cụ xử lý request của SAP cũng có điều kiện chọn instance. [SAP Help — Processing Employee Replication Requests Regularly](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/4601a973af6f4808ad7e81dd7dd72709.html)

Không thêm một instance giả vào HR-07; khi môi trường chỉ có một nguồn, ghi rõ phạm vi đó.

### 7.3. Nhánh thiếu B sau khi person đã được tạo

Điều kiện riêng trên bản sao:

- TD-07 đã tạo đúng một NV-07.
- Khoảng A đã có.
- Request DC-07 chứa khoảng B đúng.
- Phần B chưa được áp dụng do lỗi cần được xác định.

Hướng xử lý:

1. Giữ liên hệ người đã có và tham chiếu request.
2. Kiểm lỗi phụ thuộc, mapping hoặc processing của phần B.
3. Sửa đúng nguyên nhân.
4. Chọn xử lý lại request đã có hoặc gửi bù theo yêu cầu giải pháp.
5. Kiểm B từ 16/07, A đến 15/07.
6. Kiểm không tạo person/employment mới ngoài yêu cầu.
7. Đối chiếu payroll/cost center trước bỏ chặn.

Không khởi tạo lại toàn bộ hire với một ID khác. Nếu một tool chỉ cho thao tác create mà chưa biết liên hệ hồ sơ cũ, dừng thao tác tạo và tìm đường xử lý được hỗ trợ.

### 7.4. Phụ thuộc quan hệ và thứ tự xử lý

Một assignment có thể tham chiếu cost center, đơn vị, position hoặc manager. Chỉ các phụ thuộc được triển khai mới thuộc ca kiểm. Không tự tạo position, job hoặc quản lý giả để làm record qua validation.

Dữ liệu có thể được nhận vào staging trước khi phụ thuộc sẵn sàng. Kết quả mong đợi là chờ/từ chối rõ ràng và được áp dụng đúng sau sửa, không âm thầm dùng giá trị tổ chức cũ.

Trong mô hình combined replication được SAP mô tả, organizational assignment chỉ được xử lý khi employee master data được ghi không lỗi. Vì vậy một lỗi master data phải được giải quyết trước khi kết luận chỉ cần chạy lại quan hệ. [SAP Help — Reprocessing Employee Data Replication](https://help.sap.com/docs/successfactors-employee-central/using-data-replication-monitor/reprocessing-employee-data-replication?locale=en-US)

Không áp thứ tự này như một quy tắc giao thức cho mọi HRIS. Dùng đúng luồng mà môi trường triển khai.

## 8. Lỗi trùng hồ sơ và trùng tác động

### 8.1. Phân loại trước khi hợp nhất hoặc xóa

| Loại quan sát | Chưa thể kết luận |
|---|---|
| Hai dòng cùng NV-07 trong báo cáo | Có thể là hai khoảng phân công hợp lệ |
| Hai payroll result của cùng kỳ | Có thể là kết quả trước và sau hồi tố |
| Nhiều request cho cùng người | Có thể là retry hoặc các thay đổi khác nhau |
| Hai ID khác nhau có tên giống nhau | Có thể là hai người khác nhau |
| Hai person liên hệ cùng quyết định ngoài ý muốn | Cần xác minh trùng con người thật |
| Một person có nhiều employment | Có thể là mô hình hợp lệ, phải đọc kịch bản |
| Một khoản 150.000 xuất hiện ở payroll và FI | Có thể là cùng một tác động qua hai tầng |

Mục tiêu không phải làm số dòng ở mọi bảng bằng một. Mục tiêu là đúng số đối tượng nghiệp vụ, quan hệ và tác động ròng trong phạm vi.

### 8.2. Phân biệt người, employment và mã đăng nhập

HR-07 có một NV-07, một mã đăng nhập U-07 và hai phân công A/B. Không tạo NV-07-B hoặc U-07-B chỉ để xử lý DC-07.

Trong tích hợp EC sang SAP HCM được SAP mô tả, employment mới có thể dẫn đến personnel number mới. Do đó một người có nhiều PERNR chưa tự chứng minh lỗi; phải xác định có đúng kịch bản employment mới hay không. HR-07 không yêu cầu kịch bản đó. [SAP Help — Employments and Personnel Numbers](https://help.sap.com/docs/successfactors-employee-central-integration-to-business-suite/replicating-employee-master-data-and-organizational-assignments-from-employee-central-to-sap-erp-hcm/how-replication-of-employments-from-employee-central-results-in-personnel-numbers-in-sap-erp-hcm?state=PRODUCTION)

Không ghép bằng tên hoặc email duy nhất. Cần quyết định nguồn có thẩm quyền, khóa người/việc làm và tham chiếu quyết định. Hai ID được cấp khác nhau vẫn có thể là cùng một người bị tạo trùng.

### 8.3. Nhánh tạo trùng sau gửi lại TD-07

Đây là lỗi được tái hiện riêng trên bản sao: lần gửi lại TD-07 cùng mã/nội dung tạo thêm một hồ sơ người ngoài yêu cầu.

Ngay khi phát hiện:

1. Ngừng các lần tạo/gửi lặp tiếp theo cho phạm vi lỗi.
2. Ghi hai khóa, nguồn cấp và liên hệ với TD-07.
3. Xác định hồ sơ nào đã có assignment, công, quyền hoặc payroll.
4. Xác minh người chuẩn theo nguồn và lịch sử hợp lệ.
5. Tìm nguyên nhân thiếu/sai key mapping, sai instance, sai loại hành động hoặc nguồn tạo song song.
6. Lập phương án xử lý hồ sơ thừa bằng quy trình được sản phẩm hỗ trợ.
7. Chỉ reprocess khi quan hệ định danh đã rõ.
8. Kiểm không tạo thêm người thứ ba, không mất lịch sử và không lặp chi phí.

Không tự chọn hồ sơ có ID nhỏ hơn hoặc được tạo sớm hơn làm hồ sơ chuẩn chỉ vì tiện. Không tự xóa hồ sơ có dữ liệu downstream; cần người có thẩm quyền xác nhận và dùng quy trình correction, merge hoặc support phù hợp nếu sản phẩm hỗ trợ.

### 8.4. Key mapping cần được kiểm cùng ngữ cảnh

Một key mapping đúng phải giải thích:

~~~text
Khóa người nguồn + hệ/instance nguồn
    ↔ khóa người/việc làm đích
    ↔ quyết định được liên hệ
    ↔ thời điểm và kịch bản tạo/cập nhật
~~~

Nếu mapping đã có, thao tác create mới có thể sai. Nếu mapping chưa có nhưng đối tượng đích thực đã tồn tại, phải xác minh liên hệ qua chức năng hỗ trợ trước khi tạo thêm. Không sửa trực tiếp bảng mapping dựa trên phỏng đoán.

Trong ECS4HCM, tab chi tiết request cho xem PersonIDExternal và PERNR đã map nếu có. Đây là một bằng chứng hữu ích để phân biệt record mới với người đã được nhận trước đó. [SAP Help — Viewing Detailed Employee Replication Requests](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/viewing-detailed-information-for-employee-replication-requests)

Không lấy một tool của SAP Business ByDesign hoặc một integration guide khác để sửa mapping của ECS4HCM. Khái niệm tương tự không làm cấu trúc và thủ tục trở thành giống nhau.

### 8.5. Trùng assignment không nhất thiết trùng người

Một nhánh riêng: NV-07 vẫn là một người nhưng DC-07 replay tạo thêm bản B cùng khoảng 16/07–31/08. Phép đếm distinct người có thể vẫn đúng, trong khi số dòng công hoặc phép nối báo cáo bị nhân lên.

Kiểm:

- Khóa quan hệ và ngày bắt đầu/kết thúc.
- Hai record B có khác revision/sequence hợp lệ hay cùng bị sử dụng.
- Request nào tạo mỗi record.
- Payroll chọn một hay cả hai.
- Báo cáo có nhân bản số tiền khi nối lịch sử không.
- Quy trình xử lý record thừa phù hợp sản phẩm.

Không dùng DISTINCT để che mọi hậu quả. Nếu dữ liệu nguồn/đích thực sự có quan hệ thừa, cần sửa nguyên nhân; nếu chỉ phép nối báo cáo nhân dòng, sửa phép nối và giữ lịch sử đúng.

### 8.6. Trùng chi phí và thanh toán

Trong HR-07, phát lại OT-07 hoặc BK-RET-07 không được tạo thêm phần 150.000. Có thể có nhiều log nhưng chỉ một RET-07, một chi phí JL-RET-07 và một khoản thanh toán BK-RET-07 theo dữ kiện.

Số dư cuối bằng 0 chưa đủ chứng minh không trùng. Nếu cả chi phí và khoản chi bị nhân đôi 150.000, phải trả vẫn có thể về 0. Cần kiểm tổng phát sinh, tập chứng từ và tham chiếu nghiệp vụ.

Không phát hành khoản chi thử thứ hai trên hệ thật để chứng minh retry. Dùng bản sao hoặc môi trường kiểm thử với dữ liệu giả theo phạm vi được giao.

## 9. Chọn cách xử lý lại phù hợp

### 9.1. Bốn hành động khác nhau

| Hành động | Khi cân nhắc | Điều phải kiểm |
|---|---|---|
| Retry kỹ thuật | Lỗi tạm đã được log xác nhận, dữ liệu không cần đổi | Kết quả đích trước lần retry và cơ chế chống lặp |
| Xử lý lại request đã có | Payload đủ/đúng, lỗi xử lý đích hoặc mapping đã sửa | Request nào, phiên bản nào, dữ liệu hiện có |
| Gửi lại/gửi bù từ nguồn | Nguồn đã sửa hoặc cần lấy lại dữ liệu theo luồng | Phạm vi chọn, hiệu lực, khóa và trạng thái cũ |
| Correction nghiệp vụ | Dữ liệu sai đã tạo tác động xuống công/payroll/FI/chi | Phê duyệt, lịch sử, chênh lệch và quy trình được hỗ trợ |

Không chọn “gửi lại toàn bộ” làm câu trả lời mặc định. Cũng không cố xử lý payload cũ nếu nguồn đã thay đổi mà request không còn phản ánh quyết định đúng.

Trong MAP-07, đề yêu cầu đồng bộ CC-B, **gửi bù DC-07**, chạy lại và đối chiếu. Phải thực hiện đủ chuỗi đó trong bài thực hành, đồng thời dùng đúng chức năng của giải pháp để nhận và áp dụng.

### 9.2. Xử lý lại staging khi nguồn không cần thay đổi

SAP mô tả một trường hợp ECS4HCM: dữ liệu trường đã được nhận nhưng mapping đích chưa có; sau sửa mapping có thể xử lý lại request Failed thay vì sao chép nhân viên từ nguồn một lần nữa. Chương trình xử lý định kỳ không mặc định lấy Failed; cần chọn đúng phạm vi theo hướng dẫn. [SAP Help — Processing Employee Replication Requests Regularly](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/4601a973af6f4808ad7e81dd7dd72709.html)

Không tự đánh dấu Failed thành Open bằng sửa bảng. Dùng chức năng xử lý được hỗ trợ và chỉ chọn người/request đã xác minh.

Với công cụ hỗ trợ simulation, có thể mô phỏng trước khi ghi. Simulation giúp phát hiện lỗi nhưng chưa chứng minh dữ liệu đã được áp dụng sau đó. Cần kiểm lại live processing và dữ liệu đích.

### 9.3. Reprocess từ Data Replication Monitor

Trong phạm vi SAP mô tả, Reprocess có thể lên lịch lần replication tiếp theo cho các content type được hỗ trợ và cần quyền tương ứng. Có khác biệt giữa lỗi tạm được tự lên lịch lại với lỗi dữ liệu/mapping cần sửa nguyên nhân. [SAP Help — Reprocessing Employee Data Replication](https://help.sap.com/docs/successfactors-employee-central/using-data-replication-monitor/reprocessing-employee-data-replication?locale=en-US)

Quy trình thao tác ở mức kiểm soát:

1. Chọn đúng target, content type và nhân viên.
2. Đọc lỗi và xác minh đã sửa nguyên nhân.
3. Kiểm các request/kết quả đã có.
4. Xác định phạm vi được phép reprocess.
5. Đọc popup và tác động của tùy chọn.
6. Thực hiện theo quyết định quy trình.
7. Kiểm scheduled time, kết quả processing và dữ liệu đích.
8. Đối chiếu tác động nghiệp vụ sau chạy.

Không dùng Select All khi chỉ cần NV-07. Tập màn hình đã tải và tập lọc có thể khác điều người vận hành đang nghĩ; cần xác minh danh sách trước thao tác hàng loạt.

### 9.4. Không bỏ qua correction lock theo thói quen

Tài liệu Reprocess có tùy chọn liên quan bỏ qua data correction lock tại đích. Nếu chọn, dữ liệu có thể được truyền trong correction phase theo phạm vi chức năng.

Không mặc định chọn Yes để “cho chạy được”. Trước hết người phụ trách payroll phải xác nhận tác động với kỳ đang xử lý và quy trình cho phép. Retry lỗi danh mục không tự trao quyền bỏ qua kiểm soát kỳ lương.

Trong HR-07, trạng thái chặn MAP-07 chỉ được bỏ sau HR và kế toán ký. Nó cũng không được thay bằng lựa chọn bỏ qua một lock kỹ thuật mà không kiểm dữ liệu.

### 9.5. Không xóa monitor để gọi là sửa lỗi

SAP có chức năng xóa các entry không còn cần theo dõi trong Data Replication Monitor. Đây là quản lý bản ghi theo dõi, không phải correction của hồ sơ nhân viên hoặc chứng từ nghiệp vụ. [SAP Help — Deleting Entries from Data Replication Monitor](https://help.sap.com/docs/successfactors-employee-central/using-data-replication-monitor/deleting-entries-from-data-replication-monitor?locale=en-US&q=ignore+data+correction&state=PRODUCTION&version=2605)

Không xóa MAP-07 hoặc request chỉ để màn hình không còn Failed. Trước khi dọn log phải có kết quả đã xác nhận và chính sách lưu phù hợp; việc dọn không thuộc bước sửa nghiệp vụ của bài.

### 9.6. Chuẩn bị một lần chạy có thể tái lập

Biên bản trước chạy lại:

~~~text
Lỗi đã xác nhận:
Nguyên nhân đã sửa:
Dữ liệu nguồn hiện tại:
Request định xử lý hoặc phạm vi định gửi:
Kết quả đã có ở đích:
Hành động được chọn và lý do:
Người thực hiện/phê duyệt:
Điều kiện chặn còn giữ:
Số người và assignment trước chạy:
Tổng tiền/chứng từ trước chạy nếu có:
Kết quả mong đợi:
~~~

Sau chạy, dùng cùng điều kiện đối chiếu và ghi kết quả mới. Nếu thay bộ lọc hoặc ngày báo cáo, giải thích rõ để tránh một “kết quả tốt” chỉ do phạm vi đã thu hẹp.


## 10. Xác nhận kết quả gửi lại qua nhiều lớp

### 10.1. Không dùng một nhãn Successful cho toàn bộ kết luận

| Lớp xác nhận | Điều cần thấy |
|---|---|
| Nguồn | Quyết định đúng người, nội dung và hiệu lực |
| Lần gửi | Đúng target, content type và phạm vi đã chọn |
| Tiếp nhận | Request/thông điệp được lưu hoặc xử lý theo mô hình |
| Áp dụng | Giá trị và quan hệ thực ở đích đúng |
| Định danh | Không tạo person/employment ngoài yêu cầu |
| Thời gian | Không hở/chồng, không mất khoảng cần cho hồi tố |
| Payroll | Đầu vào đúng loại, số lượng và trách nhiệm |
| FI/CO | Chi phí/phải trả đúng, không posting lặp |
| Thanh toán | Không phát sinh khoản chi thứ hai khi replay |
| Phê duyệt | Đủ điều kiện đóng ngoại lệ và bỏ chặn |

Không phải mỗi sự cố đều cần tạo mới kết quả payroll hoặc chi tiền để thử. Nếu xử lý trước chốt, có thể dùng simulation và đối chiếu dữ liệu theo phạm vi. Nếu đã có chứng từ, dùng truy vết và quy trình correction được giao.

### 10.2. Tách số lần truyền khỏi số người và số tác động

Một bảng đối chiếu có ích:

| Đại lượng | Sau xử lý đúng HR-07 |
|---|---|
| Số lần TD-07 được truyền | Có thể nhiều trong kiểm replay |
| Số lần DC-07 được truyền | Có thể nhiều, gồm gửi bù |
| Nhân viên NV-07 | 1 |
| Phân công nghiệp vụ yêu cầu | 2 khoảng A/B |
| L-07 | Giữ bản đã khóa theo đề |
| RET-07 | Chỉ chênh 150.000 một lần |
| Chi phí bổ sung | JL-RET-07 150.000 một lần |
| Thanh toán bổ sung | BK-RET-07 150.000 một lần |

Không yêu cầu xóa hết request cũ để số lần truyền thành một. Cũng không bỏ kiểm duplicate chỉ vì màn hình hiển thị mỗi latest request.

### 10.3. Kiểm tập khóa, không chỉ số lượng

Một báo cáo có 17 dòng không chứng minh có đúng 17 người. Có thể thiếu một người và trùng một người khác. Sau gửi lại:

1. So tập khóa người trong cùng phạm vi.
2. So quan hệ nguồn–đích của NV-07.
3. So các khoảng phân công theo ngày.
4. Tìm khóa nghiệp vụ bị xử lý thành nhiều kết quả ngoài yêu cầu.
5. So giá trị quan trọng và tham chiếu.
6. Kiểm những người ngoài phạm vi không bị thay đổi.

Nếu báo cáo chỉ đếm dòng assignment, cần sửa cách chọn ngày và cách đếm. Không sửa hồ sơ đúng để làm báo cáo sai ra tổng mong muốn.

### 10.4. Kiểm giá trị từng trường trọng yếu

| Trường/nhóm | Cách kiểm sau DC-07 |
|---|---|
| Ngày hire | Vẫn 01/07/2026 theo TD-07 |
| Định danh | NV-07 và liên hệ đích không bị cấp lại ngoài yêu cầu |
| Ngày duyệt DC-07 | 13/07, không thay hiệu lực |
| Ngày bắt đầu B | 16/07 |
| Ngày kết thúc A | Đến hết 15/07 |
| Đơn vị/cost center A | A/CC-A |
| Đơn vị/cost center B | B/CC-B |
| Người duyệt công | QL-A cho phần A, QL-B cho phần B theo ca |
| Dữ liệu lịch sử | Đọc được phần cần cho OT-07 ngày 14/07 qua đúng quyền |
| Tài khoản | U-07, không phát sinh U-07-B để né lỗi |

Các tên trường kỹ thuật chưa được đề cung cấp; ghi chúng khi thực hành. Mẫu này nói điều cần chứng minh, không mô tả rằng mọi trường nằm trong một entity SAP.

### 10.5. Xác nhận lại sau lần đồng bộ bình thường tiếp theo

Một sửa cục bộ có thể bị luồng chuẩn ghi đè ở lần sau. Sau khi reprocess đúng, kiểm thêm lần đồng bộ định kỳ liên quan khi đã đến lịch:

- CC-B không biến mất hoặc đổi sang mã khác.
- DC-07 không bị record cũ ghi ngược.
- Hai khoảng vẫn liên tiếp.
- Mapping vẫn liên hệ cùng người.
- Không có assignment thừa hoặc person mới.
- Trạng thái lỗi không quay lại vì nguồn chưa được sửa.

Không chờ vô hạn trong bài nếu môi trường không có lịch chạy sẵn. Ghi rõ kiểm lần kế tiếp chưa thực hiện, người phụ trách và điều kiện cần xác nhận thay vì tuyên bố đã ổn định.

## 11. Ca HR-07: đối chiếu từ hồ sơ đến tiền

### 11.1. Dữ kiện công cần thiết cho kiểm hệ quả

Lịch giả lập thứ Hai–thứ Sáu, 8 giờ/ngày. Tại 18:00 ngày 31/07, QL-A và QL-B đã duyệt phần của mình:

| Nguồn | Cost center | Giờ thường | Giờ phép có lương | Giờ thêm | Phụ cấp |
|---|---|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 |

Ngày 09/07 có 8 giờ phép, số dư 16→8 giờ. Bốn giờ thêm B thuộc 21/07. Giờ thường và phép 50.000 đồng/giờ; giờ thêm trả trọn 75.000 đồng/giờ. Không có phụ cấp khác.

Đối chiếu lịch:

~~~text
A: 80 giờ thường + 8 giờ phép = 88 giờ theo lịch
B: 96 giờ thường = 96 giờ theo lịch
Tổng lịch: 184 = 176 giờ thường + 8 giờ phép

Giờ thêm 4 nằm ngoài giờ thường.
~~~

Hai phân công của một người giải thích hai cost center. Không tạo hai người để chia bảng công.

### 11.2. Kết quả mong đợi đầu tiên

| Khoản | CC-A | CC-B | Tổng |
|---|---:|---:|---:|
| Giờ thường | 4.000.000 | 4.800.000 | 8.800.000 |
| Phép có lương | 400.000 | 0 | 400.000 |
| Thêm giờ ban đầu | 0 | 300.000 | 300.000 |
| Phụ cấp một lần | 0 | 200.000 | 200.000 |
| **Chi phí L-07** | **4.400.000** | **5.300.000** | **9.700.000** |

Công thức:

~~~text
CC-A = (80 + 8) × 50.000 = 4.400.000
CC-B = 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000
~~~

Chứng từ 31/07:

| Mã | Nợ | Có | Số tiền |
|---|---|---|---:|
| JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |

Sau xử lý MAP-07, phải có cầu nối hai khoảng → TS-A/B → L-07 → JL-07-A/B theo đúng phạm vi. Mã chứng từ trong đề là dữ kiện học tập; dùng khóa thực tại môi trường để chứng minh.

### 11.3. Vì sao không fallback toàn tháng về A

Một nhánh sai giả định toàn bộ L-07 vào CC-A:

| Cost center | Đúng | Fallback sai | Chênh lệch |
|---|---:|---:|---:|
| CC-A | 4.400.000 | 9.700.000 | +5.300.000 |
| CC-B | 5.300.000 | 0 | -5.300.000 |
| **Tổng** | **9.700.000** | **9.700.000** | **0** |

Tổng không đổi, nhưng trách nhiệm sai. Kế toán cần nhìn cả phân bố và nguồn; cân Nợ/Có hoặc tổng payroll không thay được phép kiểm này.

Đây là lý do giữ chặn khi thiếu CC-B. Không tạo bút toán bù tùy ý ngay khi chưa biết payroll/assignment đã sai đến đâu.

### 11.4. Nhánh hiệu lực sớm 13/07

Nhánh riêng trên bản sao: B bị gán từ 13/07 do dùng ngày duyệt. Giả sử chỉ lỗi phân bổ này làm công thường ngày 13–15 bị chuyển từ A sang B, các số lượng/đơn giá và khoản khác giữ nguyên.

Ba ngày đó có 24 giờ thường trong ca:

~~~text
24 × 50.000 = 1.200.000 đồng
~~~

Kết quả sai giả định:

| Cost center | Đúng L-07 | Khi 24 giờ bị chuyển sớm | Chênh lệch |
|---|---:|---:|---:|
| CC-A | 4.400.000 | 3.200.000 | -1.200.000 |
| CC-B | 5.300.000 | 6.500.000 | +1.200.000 |
| **Tổng** | **9.700.000** | **9.700.000** | **0** |

Ngày phép 09/07 vẫn thuộc A trong nhánh này; overtime 21/07 và phụ cấp vẫn B. Không cộng lỗi fallback ở mục trước với nhánh hiệu lực sớm.

Phép tính minh họa tác động của sai ngày, không khẳng định mọi payroll sẽ tự chia như vậy. Khi thực hành, kiểm quy tắc phân bổ thực tế và kết quả đã quan sát.

### 11.5. Hồi tố OT-07 kiểm lịch sử sau điều chuyển

Ngày 05/08, QL-A xác nhận OT-07 bị bỏ sót: 2 giờ thêm ngày 14/07. HR duyệt bổ sung 06/08 qua hồi tố, không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A.

~~~text
2 × 75.000 = 150.000
Ngày 14/07 thuộc A/CC-A
RET-07 ghi phần chênh trong tháng 8 về CC-A
L-07 giữ nguyên
~~~

JL-RET-07 ngày 06/08: Nợ chi phí CC-A/Có lương phải trả 150.000. BK-RET-07 ngày 07/08: Nợ lương phải trả/Có tiền gửi 150.000.

Nếu xử lý lại assignment làm mất A, quy trình hồi tố có thể không tìm đúng trách nhiệm. Không sửa OT sang B hoặc ngày 16/07 để làm hết lỗi.

### 11.6. Hai cách báo cáo sau hồi tố

| Góc nhìn | Thành phần 1 | Thành phần 2 | Tổng |
|---|---:|---:|---:|
| Theo kỳ ghi sổ | Tháng 7: 9.700.000 | Tháng 8: 150.000 | 9.850.000 |
| Theo tháng làm việc và cost center | CC-A: 4.550.000 | CC-B: 5.300.000 | 9.850.000 |

Không thêm payroll thường kỳ tháng 8; ca chỉ xét các chứng từ đã cho. Hai hàng là hai cách nhóm cùng phạm vi, không cộng thành 19.700.000.

Nếu báo cáo sau sửa cho tổng đúng nhưng khác 4.550.000/5.300.000, cần xác định sai ngày gốc, assignment hoặc cách nhóm trước khi đóng ngoại lệ.

### 11.7. Tiền phải trả và tiền ra là phép kiểm khác

Ngày 10/07 có ADV-07 1.000.000: Nợ tạm ứng/Có tiền gửi. Ngày 31/07 OFF-07: Nợ lương phải trả/Có tạm ứng 1.000.000. Sau cấn trừ, tạm ứng 0 và phải trả còn 8.700.000.

CHI-07 có một dòng NV-07. Biên nhận file chưa đủ tất toán; chỉ đối chiếu khi có BK-07 ngày 03/08 thanh toán 8.700.000.

Sau bổ sung:

~~~text
Hai tệp lương:
8.700.000 + 150.000 = 8.850.000

Cộng tạm ứng đã chi:
8.850.000 + 1.000.000 = 9.850.000 tiền ra

Sau 07/08:
Tạm ứng = 0
Lương phải trả = 0
~~~

Không gọi chênh giữa L-07 9.700.000 và CHI-07 8.700.000 là lỗi sync thiếu 1.000.000. Nó có cầu nối tạm ứng theo dữ kiện. Chỉ so cùng tầng nghiệp vụ để tránh correction sai.

## 12. Bộ thử gửi lại có bằng chứng trước/sau

### 12.1. Tập chuẩn trước thử

Đối với một bản sao đã đạt dữ kiện đúng, ghi:

| Đại lượng chuẩn | Giá trị |
|---|---|
| NV-07 | 1 người |
| Khoảng A | 01/07–15/07, A/CC-A/QL-A |
| Khoảng B | 16/07–31/08, B/CC-B/QL-B |
| Giờ lịch | 184 |
| Giờ thường/phép/thêm ban đầu | 176/8/4 |
| Chi phí L-07 | 9.700.000 |
| Chi phí RET-07 | 150.000 |
| Chi phí theo ngày làm sau hồi tố | CC-A 4.550.000; CC-B 5.300.000 |
| Hai tệp lương | 8.850.000 |
| Tiền ra gồm tạm ứng | 9.850.000 |

Không yêu cầu mọi test chạy đến thanh toán. Khi chỉ thử master data, giữ bằng chứng số người và assignment; phần tiền có thể được kiểm bằng mô phỏng hoặc kết quả đã có trong môi trường theo phạm vi.

### 12.2. Các lần phát lại cần tách

| Thử | Mong đợi |
|---|---|
| TD-07 cùng mã/nội dung | Không person/employee mới ngoài yêu cầu |
| DC-07 cùng mã/nội dung sau thành công | Hai khoảng giữ đúng, không B lặp |
| DC-07 gửi bù sau MAP-07 | Áp dụng B đúng 16/07 sau khi CC-B sẵn sàng |
| OT-07 cùng nội dung sau RET-07 | Không bảng/chi phí bổ sung thứ hai |
| BK-RET-07 cùng thông báo | Không khoản chi thứ hai |
| Lần đồng bộ định kỳ tiếp theo | Không ghi đè về trạng thái sai |

Không thay khóa TD-07 thành một mã mới rồi gọi là kiểm replay. Cùng quyết định cần được thử đúng tham chiếu, nội dung và đường vào mà thiết kế xử lý.

### 12.3. Mẫu bảng so sánh

| Phép kiểm | Trước gửi lại | Sau gửi lại | Kết luận |
|---|---|---|---|
| Số người và mapping | Ghi thực tế | Ghi thực tế | Không tăng ngoài yêu cầu |
| Ngày A/B | Ghi thực tế | Ghi thực tế | Giữ hiệu lực |
| Mã cost center | Ghi thực tế | Ghi thực tế | Đúng nguồn |
| Request/confirmation | ID và trạng thái | ID và trạng thái | Liên hệ được lần xử lý |
| Tác động tiền nếu có | Tổng và chứng từ | Tổng và chứng từ | Không lặp |
| Ngoại lệ/chặn | Trạng thái | Trạng thái | Chỉ bỏ theo điều kiện |
| Dữ liệu ngoài phạm vi | Mẫu được chọn | Mẫu sau | Không thay ngoài dự kiến |

Kết quả có thể là Failed/Pending với không tác động mới nếu nguyên nhân chưa được sửa. Đó không phải thành công nghiệp vụ, dù ít nhất đã không tạo duplicate. Báo cáo cần tách hai nhận định.

### 12.4. Lần gửi lại thất bại vì nguyên nhân khác

Sau sửa CC-B, request có thể bộc lộ một trường bắt buộc khác. Không kết luận sửa CC-B sai chỉ vì chưa hoàn tất toàn bộ. Ghi:

- Nguyên nhân cũ đã được giải quyết bằng bằng chứng.
- Lỗi mới hoặc lỗi trước đó chưa hiện rõ.
- Tác động đã có.
- Chặn nghiệp vụ vẫn giữ nếu điều kiện chưa đủ.
- Người chịu trách nhiệm và bước tiếp.

Không đóng MAP-07 như hoàn tất toàn hồ sơ nếu còn lỗi ảnh hưởng sẵn sàng payroll. Có thể ghi “CC-B đã xử lý, hồ sơ tiếp tục chờ lỗi khác” theo hệ thống theo dõi được thiết kế.

## 13. Không nhầm lỗi quyền với lỗi hồ sơ

### 13.1. INC-07 là nhánh độc lập

Theo HR-07, U-07 thấy app nhưng thao tác B bị từ chối **08:10 ngày 16/07**. INC-07 xác định role mới thiếu phạm vi B. Sau phê duyệt và chỉnh đúng, **09:00 phiên mới**: B thành công, A vẫn bị từ chối.

Không sửa assignment, tạo employee mới hoặc đổi CC-B để giải quyết một lỗi quyền đã được xác định. Cũng không cấp toàn NS01 chỉ để B chạy.

Nếu chưa xác định nguyên nhân, so dữ liệu B ở nguồn/đích với kết quả authorization/log của hành động. Chỉ chuyển nhóm xử lý sau khi có bằng chứng đủ rõ, không suy từ một thông báo chung.

### 13.2. Giữ quyền theo ngày trong lúc xử lý lỗi

| Mốc | Được phép | Phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập A | Ghi B, tự duyệt, xem lương người khác |
| 16/07 | U-07 nhập B, QL-B duyệt B | U-07 ghi A, QL-A sửa hồ sơ hiện tại |
| 06/08 | Nhóm lương đọc OT-07 đã duyệt để hồi tố | Sửa trực tiếp L-07, tự duyệt tệp chi |

Nhập lại DC-07 không được cấp lại quyền A đã mất. Khi tái hiện giữ nhầm role A trên bản sao, phải thu hồi đúng nguồn cấp và thử phiên mới, lưu mã yêu cầu/người/thời gian/kết quả trước sau.

Đề chưa chỉ định quyền kỹ thuật của mỗi ứng dụng; kiểm từng hệ thực tế. Quyền xem HR không tự chứng minh quyền ghi nghiệp vụ.

### 13.3. Báo cáo và quyền quan sát

Để kiểm số người, dùng 9 nhân viên nền A và 7 nền B chỉ cho phép đếm; không đưa họ vào payroll thử.

| Mốc | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 và 31/07 | 9 | 8 | 17 |

BI-A chỉ thấy tổng A; BI-AB thấy cả hai; BI-0 không thấy dữ liệu. Cả ba không được xem lương cá nhân qua drilldown hoặc export.

Nếu BI-A không thấy B, chưa đủ để gọi assignment B mất. Kiểm bằng tài khoản đúng scope hoặc bằng chứng của người có quyền. Nếu báo cáo có 18 do đếm hai phân công NV-07, cần tách lỗi báo cáo với duplicate person thực.

Nhánh TV-07 hiệu lực 00:00 ngày 01/09 được thử riêng trên bản sao, không tính thêm lương; tổng người còn 16. U-07 bị từ chối login/giao dịch, chỉ người có quyền lưu trữ tra lịch sử. Không xóa hồ sơ để sửa một báo cáo hoặc làm hết quyền.


## 14. Bài thực hành tự đối chiếu

### 14.1. Đề A: MAP-07 và gửi bù DC-07

Dùng dữ kiện HR-07, không thêm mã kỹ thuật hoặc thời gian gửi bù chưa được cung cấp:

1. Ghi hiện tượng, nguyên nhân đã cho và bước nghiệp vụ phải chặn.
2. Liệt kê bằng chứng phải lấy trước xử lý lại.
3. Trình bày chuỗi đồng bộ CC-B, gửi bù DC-07 và đối chiếu.
4. Sau gửi bù, monitor báo đã nhận. Có được bỏ chặn ngay không?
5. Viết hai khoảng ngày mong đợi.
6. Nêu phép kiểm không nhân bản nhân viên hoặc phân công.
7. Nếu tổng 9.700.000 đều vào CC-A, ca có đạt không? Tính chênh phân bố.
8. Ai phải xác nhận trước bỏ chặn theo đề?

### 14.2. Tự đối chiếu Đề A

**Câu 1:** Hệ đích thiếu CC-B khi nhận DC-07; ghi MAP-07, chặn chốt lương NV-07. Không tự gán toàn tháng CC-A.

**Câu 2:** Quyết định DC-07 đúng; source/request chứa B/CC-B từ 16/07; danh mục đích thiếu; log đúng target; khóa người đã có; phần dữ liệu đã áp dụng; trạng thái chặn và số người/phân công trước chạy.

**Câu 3:** Đồng bộ CC-B → kiểm tại đích đúng khóa/ngữ cảnh/hiệu lực → gửi bù DC-07 → xử lý theo mô hình → kiểm A/B và một người → đối chiếu công/chi phí → xác nhận HR/kế toán → bỏ chặn.

**Câu 4:** Chưa. Tiếp nhận chưa thay cho áp dụng và nghiệm thu nghiệp vụ.

**Câu 5:** A 01/07 đến hết 15/07, CC-A, QL-A; B 16/07 đến hết 31/08, CC-B, QL-B. Không đổi B sang ngày retry.

**Câu 6:** Một NV-07; đúng hai phân công; không B lặp, không khoảng thứ ba, không person/employment mới ngoài yêu cầu. Kiểm cả liên hệ khóa và ngày, không chỉ số dòng.

**Câu 7:** Không đạt. CC-A thừa 5.300.000, CC-B thiếu 5.300.000 dù tổng công ty đúng.

**Câu 8:** HR và kế toán ký xác nhận. Nhóm kỹ thuật báo đã sửa không tự thay điều kiện này.

### 14.3. Đề B: ba nhánh lỗi riêng

Mỗi nhánh bắt đầu từ một bản sao riêng của ca:

- **Nhánh B1:** Source DC-07 đúng nhưng target gán B từ 13/07. Giả sử chỉ 24 giờ thường ngày 13–15 bị chuyển sớm A→B.
- **Nhánh B2:** TD-07 đã tạo một người và A; DC-07 payload đúng nhưng B chưa áp dụng.
- **Nhánh B3:** Gửi lại TD-07 cùng mã/nội dung tạo người thứ hai ngoài yêu cầu.

Yêu cầu:

1. Với B1, tìm điểm sai đầu tiên cần kiểm; tính ảnh hưởng cost center theo giả định.
2. Với B2, có nên tạo lại hire không? Cần đọc những gì trước reprocess?
3. Với B3, vì sao không xóa ngay hồ sơ vừa tạo? Cần xác định ảnh hưởng nào?
4. Cùng tên/email có đủ căn cứ gộp không?
5. Nếu một người có hai result do hồi tố, có được coi ngay là duplicate?
6. Nếu một report đếm 18 nhưng viewer chỉ một NV-07 với hai khoảng đúng, cần điều tra lớp nào?
7. Với cả ba nhánh, viết kết quả mong đợi sau sửa và sau replay.

### 14.4. Tự đối chiếu Đề B

**Câu 1:** So request/mapping/target vì source đã đúng. 24×50.000=1.200.000 chuyển sai trách nhiệm. A còn 3.200.000, B thành 6.500.000, tổng vẫn 9.700.000. Sửa ngày đúng và xử lý kết quả đã bị tác động theo quy trình, không chỉ chỉnh báo cáo.

**Câu 2:** Không tạo lại hire. Đọc key mapping, request hiện có/trước đó, phần person/A đã ghi, lỗi B, phụ thuộc/mapping và ảnh hưởng downstream. Chọn xử lý phần còn thiếu hoặc gửi bù đúng luồng.

**Câu 3:** Hồ sơ thừa có thể đã liên hệ công, quyền, payroll hoặc chứng từ. Cần xác minh person chuẩn, nguyên nhân mapping/kịch bản và phương án correction được hỗ trợ. Không xóa trực tiếp bảng.

**Câu 4:** Không. Cần khóa, nguồn, lịch sử và xác minh đủ thẩm quyền để tránh ghép nhầm người.

**Câu 5:** Không. Kết quả trước/sau hồi tố có thể hợp lệ; phải đọc kỳ, trạng thái và quan hệ result.

**Câu 6:** Phép chọn ngày, nối lịch sử và đếm ở báo cáo; đồng thời kiểm không có nguồn dữ liệu khác tạo duplicate. Không xóa phân công hợp lệ để ép tổng.

**Câu 7:** Một NV-07, A đến 15/07, B từ 16/07; đúng CC-A/B, không hở/chồng/lặp. Replay không tăng người hoặc phân công, tác động tiền đúng phạm vi đã được correction và đối chiếu.

### 14.5. Đề C: chọn reprocess và xác nhận tiền

1. Request đã nhận đủ trường, nhưng mapping đích thiếu. Sau sửa mapping, có bắt buộc lấy lại toàn bộ nguồn không?
2. Nếu source chứa sai ngày, xử lý payload cũ có thể giải quyết đúng không?
3. Khi Reprocess hỏi bỏ qua correction lock, có mặc định chọn Yes không?
4. Xóa một entry Failed khỏi monitor có sửa assignment không?
5. OT-07 ngày gốc 14/07 được duyệt 06/08. Nêu số tiền, cost center và cách giữ L-07.
6. Sau phát lại OT-07/BK-RET-07, cần kiểm gì ngoài số dư phải trả 0?
7. Tính tổng hai tệp lương và tổng tiền ra gồm tạm ứng.
8. Nếu tổng chi phí và tiền ra đều 10.000.000 sau replay, còn phải trả 0, có đạt ca không?

### 14.6. Tự đối chiếu Đề C

1. Không luôn bắt buộc. Nếu giải pháp có request staging đầy đủ và hỗ trợ reprocess sau sửa mapping, dùng đúng cơ chế đó. MAP-07 vẫn phải gửi bù DC-07 theo yêu cầu ca.
2. Không nếu payload không còn phản ánh dữ kiện đúng. Cần sửa source theo quy trình rồi lấy/gửi dữ liệu phù hợp.
3. Không. Đó là tác động đến kiểm soát kỳ lương, phải theo quyết định vận hành được phê duyệt.
4. Không. Đó là thao tác quản lý record theo dõi.
5. 2×75.000=150.000 về CC-A; RET-07 chỉ phần chênh; giữ nguyên L-07 đã khóa.
6. Kiểm một RET-07, một chi phí và một khoản chi theo tham chiếu; tổng phát sinh, ngày gốc, cost center, request và tác động ròng.
7. 8.700.000+150.000=8.850.000; thêm ADV-07 1.000.000=9.850.000.
8. Không. Thừa 150.000; số dư 0 không bù được tác động lặp. Dừng gửi lại và xử lý correction theo quyền/phê duyệt.

Nếu chưa thực hiện trên SAP, toàn bộ đáp án chỉ điền ở cột mong đợi. Cột quan sát ghi “chưa thực hiện”. Không kết luận kỹ thuật đã thành công từ phép tính giấy.

## 15. Biên bản đóng lỗi có thể kiểm chứng

### 15.1. Bảng kết quả theo từng tiêu chí

| Tiêu chí | Mong đợi | Quan sát | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Nguyên nhân | Đã xác nhận đúng lớp | Điền thực tế | Log/nguồn/request | Chưa kiểm/đạt/lệch |
| Danh mục | CC-B dùng được tại đích | Điền thực tế | Khóa/ngày/phạm vi | Theo thực tế |
| Định danh | Một NV-07, mapping đúng | Điền thực tế | Viewer/key mapping | Theo thực tế |
| Assignment | A/B đúng hai khoảng | Điền thực tế | Dữ liệu đích | Theo thực tế |
| Gửi lại | Không tác động lặp | Điền thực tế | Trước/sau/references | Theo thực tế |
| Công/payroll | TS-A/B và L-07 đúng | Điền thực tế | Kết quả được phép xem | Theo thực tế |
| Chi phí | 4.400.000/5.300.000 | Điền thực tế | JL-07-A/B hoặc tương ứng | Theo thực tế |
| Hồi tố | 150.000 CC-A | Điền thực tế | OT/RET/JL-RET | Theo thực tế |
| Chặn | Chỉ bỏ sau đủ xác nhận | Điền thực tế | HR/kế toán | Theo thực tế |
| Quyền | Không mở ngoài nhiệm vụ | Điền thực tế | Thử user/phiên | Theo thực tế |

Không gộp “đã sửa mapping” và “đã đạt toàn bộ nghiệp vụ” vào cùng một tick. Nếu còn bước chờ, ghi rõ.

### 15.2. Mô tả kết luận theo bằng chứng

Một kết luận tốt cho MAP-07 có thể theo mẫu:

~~~text
Nguyên nhân:
Request DC-07 tham chiếu CC-B, nhưng CC-B chưa được áp dụng tại target đã chọn.

Khắc phục:
Đã đồng bộ danh mục và kiểm khóa/ngữ cảnh/hiệu lực.
Đã gửi bù DC-07 và xử lý bằng chức năng phù hợp môi trường.

Kết quả:
Một NV-07.
A 01–15/07, B 16/07–31/08, không hở/chồng.
Không phân công thừa khi replay.
Công và chi phí được đối chiếu theo hai khoảng.

Điều kiện nghiệp vụ:
HR và kế toán đã xác nhận trước bỏ chặn.

Giới hạn:
Nêu phần chưa chạy hoặc ngoài phạm vi, nếu có.
~~~

Đây là mẫu cách viết, không phải biên bản đã ký. Chỉ thay câu sang “đã” khi có kết quả quan sát thực tế và bằng chứng tương ứng.

### 15.3. Phân công xử lý

| Loại quyết định | Người/nhóm cần xác định |
|---|---|
| Dữ liệu nhân sự và ngày hiệu lực | HR/chủ quy trình |
| Master CC-B và trách nhiệm chi phí | Chủ dữ liệu tài chính/kế toán |
| Mapping và nội dung giao diện | Nhóm triển khai tích hợp |
| Reprocess/monitor/job | Nhóm vận hành theo quyền |
| Person/employment có khả năng trùng | Chủ dữ liệu và nhóm chuyên trách sản phẩm |
| Correction payroll/FI/chi | Các vai trò phê duyệt độc lập theo quy trình |
| Đối chiếu source→chi phí | SAP Functional |
| Quyền cũ/mới và phiên | Operations/chủ ứng dụng |
| Headcount và quyền BI | Data Analytics/chủ báo cáo |

Nhóm kỹ thuật không tự đổi ngày hiệu lực để hết lỗi. HR cũng không tự sửa mapping hoặc xóa request staging nếu không được giao quyền. Các quyết định cần được nối trong một hồ sơ xử lý để tránh người sau lặp lại bước create.

## 16. Kiểm tra sau khắc phục và phòng ngừa tái diễn

### 16.1. Chọn kiểm hồi quy theo nguyên nhân

Sau sửa, chỉ mở rộng kiểm phù hợp phạm vi ảnh hưởng:

- Mapping CC-B thay đổi có ảnh hưởng người khác dùng cùng mã hoặc luồng không?
- Rule effective date có áp dụng cho mọi chuyển đơn vị hay một loại sự kiện?
- Key mapping sai là một người hay một source instance?
- Reprocess chạy nhầm nhiều người có tạo biến động ngoài scope không?
- Dữ liệu thù lao/time dùng chung field có còn đúng đơn vị/ngày không?
- Cơ chế chống lặp có bao phủ các đường vào thực tế được sử dụng không?

Không lặp toàn bộ bộ kiểm tuyển dụng hoặc payroll khi không có lý do liên quan. Cũng không bỏ mẫu liên quan nếu mapping chung đã thay đổi.

### 16.2. Kiểm soát phòng ngừa phù hợp

| Nguyên nhân đã xác nhận | Kiểm soát có ích |
|---|---|
| Danh mục đến chậm | Theo dõi phụ thuộc và gate trước dùng |
| Mã/label bị nhầm | Mapping theo khóa, validation và mẫu dữ liệu |
| Ngày hiệu lực bị lấy từ ngày gửi | Đặc tả rõ field và kiểm ngày biên |
| Source lịch sử bị lọc mất | Rà scope query/FTSD/cutover và ca hồi tố |
| Person đã có nhưng create lại | Key mapping và kiểm kết quả trước retry |
| Assignment lặp | Khóa quan hệ/phiên bản và phép kiểm replay |
| Request Failed không được xử lý tiếp | Danh sách ngoại lệ, owner và đường reprocess |
| Người dùng chọn toàn đợt | Giới hạn scope, xác nhận danh sách và quyền |
| Monitor bị xóa để hết lỗi | Tách correction nghiệp vụ với dọn dữ liệu theo dõi |
| Hậu quả tiền bị bỏ qua | Cầu nối số lượng, chi phí, nghĩa vụ và khoản chi |

Các kiểm soát phải phù hợp khả năng sản phẩm và được triển khai rõ. Không hứa một rule sẽ ngăn toàn bộ duplicate ở mọi hệ.

### 16.3. Những cách xử lý cần tránh

| Cách làm | Vì sao không đáp ứng bài |
|---|---|
| Bấm gửi lại liên tục trước đọc lỗi | Không sửa nguyên nhân, tăng nguy cơ tác động lặp |
| Thiếu CC-B thì dùng CC-A | Sai trách nhiệm, bị HR-07 bác |
| Đổi hiệu lực sang ngày retry | Sai quyết định DC-07 |
| Tạo employee/user mới để vào B | Phá định danh và che lỗi |
| Chỉ so tổng công ty | Bỏ sót phân bổ sai A/B |
| Xóa record Failed khỏi monitor | Không sửa dữ liệu nghiệp vụ |
| Sửa trực tiếp bảng staging/key mapping | Bỏ qua cơ chế và dấu vết được hỗ trợ |
| Gộp người theo tên/email | Có thể ghép nhầm người |
| Xóa person thừa trước kiểm downstream | Có thể mất liên hệ công/payroll/chứng từ |
| Bỏ qua correction lock mặc định | Có thể tác động kỳ lương ngoài quyết định |
| Thấy transport success là bỏ chặn | Chưa xác nhận dữ liệu và phê duyệt |
| Số dư cuối 0 nghĩa là không trùng | Chi phí và khoản chi cùng lặp vẫn có thể cân |

Kết quả cần đạt là một chuỗi có thể truy lại: **lỗi nào đã xảy ra, nguồn nào đúng, lớp nào được sửa, request nào được xử lý, đối tượng nào đã tồn tại và phép đối chiếu nào chứng minh gửi lại không tạo tác động thừa**. Với HR-07, một NV-07 phải giữ đúng hai khoảng A/B, MAP-07 chỉ được bỏ chặn sau xác nhận, và mọi lần phát lại vẫn bảo toàn số tiền đúng trong phạm vi ca.
