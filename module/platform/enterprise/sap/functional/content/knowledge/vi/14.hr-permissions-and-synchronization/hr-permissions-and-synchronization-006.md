# Đối chiếu định danh, số lượng hồ sơ, trạng thái việc làm và trường dữ liệu giữa nguồn với hệ thống nhận

Một luồng đồng bộ có thể báo đã gửi xong nhưng hệ thống nhận vẫn thiếu phân công mới. Hai bên có cùng 17 người nhưng một người được ghép nhầm định danh. Một hồ sơ đã nghỉ việc có thể còn lịch sử hợp lệ, trong khi tài khoản đăng nhập vẫn phải bị chặn. Vì vậy, nghiệm thu đồng bộ HR không thể chỉ dựa vào số dòng, màu xanh của một job hoặc ảnh hồ sơ hiện tại.

Đối chiếu cần chứng minh bốn điều: **đúng đối tượng, đủ bản ghi trong cùng phạm vi, đúng trạng thái tại cùng thời điểm và đúng giá trị trường sau quy đổi đã thống nhất**. Với SAP Functional, chuỗi bằng chứng còn phải nối được dữ liệu nhân sự đến phân bổ chi phí; một nhân viên tồn tại ở đích chưa chứng minh lương đã vào đúng trung tâm chi phí.

Bài dùng tình huống HR-07 để xây dựng bộ đối chiếu nguồn–đích có thể thực hiện và bàn giao. Các bảng kết quả là kỳ vọng học tập; bài không xác nhận đã chạy một tenant hay hệ thống SAP thực tế.

## 1. Phạm vi đối chiếu và trách nhiệm

### 1.1. Nguồn và đích phải được gọi tên theo từng luồng

“Nguồn HR” và “đích payroll” chỉ là mô tả nghiệp vụ. Khi thực hiện, ghi rõ hệ thống, tenant/client, product, edition, release, đối tượng dữ liệu và chiều truyền. Employee Central → payroll khác ERP HCM → Employee Central; cách đọc log, khóa và quy tắc cập nhật cũng có thể khác.

Trong bài, mô hình tổng quát là:

~~~text
Dữ liệu nhân sự đã được duyệt ở nguồn
    → trích xuất theo phạm vi và thời điểm
    → chuyển đổi, ánh xạ, truyền
    → tiếp nhận/chờ xử lý ở đích
    → ghi dữ liệu nghiệp vụ ở đích
    → đối chiếu người, lịch sử, trạng thái, trường
    → đối chiếu tác động công/lương/chi phí thuộc phạm vi
~~~

Không mặc định mọi triển khai đều có cùng middleware, staging area hoặc tên trạng thái. Những hướng dẫn sản phẩm trong bài chỉ áp dụng khi dùng đúng giải pháp được dẫn.

### 1.2. Bốn lớp kiểm không thay thế nhau

| Lớp | Câu hỏi cần trả lời | Ví dụ chưa đủ |
|---|---|---|
| Định danh | Bản ghi đích có thuộc đúng người/employment không? | Trùng họ tên |
| Số lượng | Có đủ tập đối tượng và record theo grain đã chọn không? | Tổng hai bên bằng nhau |
| Trạng thái | Trạng thái có đúng tại ngày hiệu lực và nhánh dữ liệu không? | Một field hiện chữ Active |
| Trường dữ liệu | Mã, ngày, tổ chức, cost center và quan hệ có đúng sau mapping không? | Giao diện hiện cùng nhãn |

Một kết quả có thể đạt lớp này và trượt lớp khác. Ví dụ đích đủ một NV-07 nhưng còn CC-A từ 16/07: định danh có thể đúng, số người có thể đúng, trường phân công và phân bổ theo ngày vẫn sai.

### 1.3. Vai trò của SAP Functional

SAP Functional xác định ý nghĩa nghiệp vụ, tiêu chí so sánh và tác động đến quy trình. Nhóm tích hợp cung cấp request/payload, trạng thái xử lý và cách phát lại. HR xác nhận danh tính, sự kiện và khoảng hiệu lực. Kế toán xác nhận đối tượng chi phí và chứng từ. Quản trị quyền xác nhận quyền đọc dùng cho đối chiếu và quyền sử dụng sau đồng bộ.

Không sửa khóa, status hoặc cost center trực tiếp chỉ để bảng so sánh hết đỏ. Mọi thay đổi phải theo nơi sở hữu dữ liệu và quy trình được phê duyệt; sau sửa cần đọc lại ở đích.

## 2. Dữ kiện HR-07 cần dùng

### 2.1. Người, tài khoản và sự kiện

Công ty giả lập NS01, giờ Việt Nam, tiền VND. Dữ liệu chỉ để kiểm thử; bỏ qua thuế, bảo hiểm và khoản ngoài đề. Không dùng hồ sơ, tài khoản hoặc ngân hàng thật.

NV-07 vào làm ngày 01/07/2026 theo TD-07; mã đăng nhập là U-07. DC-07 được duyệt 13/07 và có hiệu lực từ 00:00 ngày 16/07. Hai đơn vị A và B cùng thuộc NS01.

| Khóa phân công của đề | Từ ngày | Đến hết ngày trong phạm vi ca | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Đề quy định **một nhân viên, hai bản ghi phân công**, không phải hai nhân viên. Nhập lại TD-07 hoặc DC-07 cùng mã và cùng nội dung không tạo đối tượng trùng.

NV-07, NV-07/A, NV-07/B và U-07 là các mã trong bài. Không tự khẳng định NV-07 chính là personIdExternal, U-07 chính là userId của EC, hoặc NV-07/B là assignmentIdExternal. Phải map chúng vào trường thực tế của môi trường được dùng.

Mốc 31/08 là cuối khoảng B được đề cung cấp. Không tự coi đó là ngày nghỉ việc của mọi nhánh hoặc tự kéo dài phân công vô hạn khi chưa có dữ kiện. Nhánh TV-07 bên dưới có quyết định riêng.

### 2.2. Nhánh thiếu dữ liệu chủ MAP-07

Khi nhận DC-07, hệ thống đích chưa có CC-B. Ghi ngoại lệ MAP-07 và chặn chốt lương của NV-07. Không tự đưa cả tháng về CC-A.

Cách xử lý của ca:

1. Đồng bộ CC-B.
2. Gửi bù/phát lại DC-07 có kiểm soát.
3. Chạy lại rồi đối chiếu hai khoảng hiệu lực.
4. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

Đây là nhánh trọng tâm để phân biệt “nguồn đã có”, “message đã đi” và “đích đã ghi đúng”.

### 2.3. Mốc số lượng để kiểm báo cáo

Có 9 nhân viên nền ở A, 7 ở B; họ không thay đổi trong kỳ và chỉ dùng đếm người, không nằm trong bảng lương thử.

| Ngày/nhánh | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 hiệu lực 01/09 trên bản sao | 9 | 7 | 16 |

BI-A chỉ được thấy tổng số người của A; BI-AB được thấy cả hai đơn vị; BI-0 không được thấy dữ liệu. Cả ba không được xem lương cá nhân qua chi tiết hoặc xuất tệp. Do đó số mà một tài khoản thấy chưa chắc là toàn bộ số tồn tại trong dữ liệu.

### 2.4. Mốc chi phí và hồi tố

Đầu vào đã duyệt lúc 18:00 ngày 31/07:

| Bảng công | Trung tâm | Giờ thường | Phép có lương | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |

Giờ thường/phép 50.000 đồng/giờ; OT được duyệt trả trọn 75.000 đồng/giờ và nằm ngoài giờ thường. Có 184 giờ theo lịch, gồm 176 giờ thực làm trong ca và 8 giờ phép ngày 09/07. Số dư phép từ 16 xuống 8 giờ. Bốn giờ OT của B vào 21/07.

L-07 tháng 7 là 9.700.000. Đã ứng ADV-07 1.000.000 ngày 10/07; sau cấn trừ OFF-07, số phải trả còn 8.700.000. CHI-07 có một dòng NV-07; chỉ đối chiếu tất toán khi có BK-07 ngày 03/08.

OT-07 bổ sung 2 giờ làm ngày 14/07, QL-A xác nhận 05/08, HR duyệt 06/08. Giữ nguyên L-07 đã khóa. RET-07 là chênh lệch 150.000 trong tháng 8, vào CC-A theo ngày làm việc gốc. Không chuyển khoản đó sang CC-B. CHI-RET-07 có một dòng 150.000, đối chiếu với BK-RET-07 ngày 07/08. Phát lại OT hoặc bank message không tạo bảng, chi phí hoặc chi lần thứ hai.

Các số này là điểm kiểm tác động dữ liệu; bài không yêu cầu tạo thêm bảng lương thường kỳ tháng 8.

### 2.5. Nhánh nghỉ việc và nhánh quyền

TV-07 trên bản sao có hiệu lực từ 00:00 ngày 01/09. U-07 phải bị chặn đăng nhập/giao dịch; người có quyền lưu trữ vẫn đọc lịch sử đúng phạm vi. Không tính thêm lương.

Nhánh Fiori INC-07: lúc 08:10 ngày 16/07, U-07 thấy app nhưng thao tác B bị từ chối vì thiếu scope B. Sau sửa được duyệt, phiên mới 09:00 phải làm được B và vẫn bị chặn A. Không suy lỗi dữ liệu phân công chỉ từ một lần user bị từ chối; không suy quyền ghi chỉ từ việc xem được hồ sơ HR.

## 3. Lập hợp đồng đối chiếu trước khi lấy số

### 3.1. Chốt phạm vi để hai bên thực sự so cùng thứ

Một lần đối chiếu cần một bộ tham số chung:

| Thành phần | Câu hỏi cần chốt |
|---|---|
| Chiều truyền | Hệ thống nào là nguồn, hệ thống nào nhận? |
| Đối tượng | Person, employment, job history, time hay đối tượng khác? |
| Grain | Một dòng đại diện người, employment, time slice hay message? |
| Phạm vi tổ chức | NS01, A/B, nhóm nhân viên nào? |
| Trạng thái | Active, inactive và dữ liệu lịch sử nào được lấy? |
| As-of date | Trạng thái nghiệp vụ tại ngày nào? |
| Cutoff trích xuất | Dữ liệu đã được chấp nhận đến thời điểm nào? |
| Cửa sổ hiệu lực | Chỉ ngày hiện tại hay cả 01/07–31/08? |
| Mốc thay đổi | Full load, delta từ watermark nào, phiên bản nào? |
| Quyền đọc | Actor có đủ dữ liệu trong phạm vi đối chiếu không? |
| Chuẩn so sánh | Mã chuẩn, kiểu dữ liệu, null, múi giờ, khoảng ngày |
| Tiêu chí kết thúc | Khớp tập khóa, giá trị, trạng thái đích và tác động liên quan |

Không có hợp đồng này, “nguồn 17, đích 16” chưa phải một lỗi đã định nghĩa. Nguồn có thể đếm active person của NS01 trong khi đích đếm một đơn vị hoặc loại inactive đã nghỉ việc.

### 3.2. Phân biệt ba loại thời gian

- **Ngày hiệu lực nghiệp vụ:** DC-07 bắt đầu tác động ngày 16/07.
- **Thời điểm nguồn chấp nhận thay đổi:** DC-07 được duyệt 13/07; hệ thống có thể có timestamp ghi nhận/commit riêng.
- **Thời điểm đích tiếp nhận và xử lý:** phải lấy từ bằng chứng truyền/xử lý thực tế, đề không cho sẵn.

Một bản ghi có thể đã tồn tại ở đích từ trước 16/07 nhưng còn future-dated. Một bản ghi được nhập hôm nay có thể sửa ngày hiệu lực trong quá khứ. Không lấy timestamp message thay cho effective date.

~~~text
Câu hỏi A: Tại ngày 15/07, NV-07 thuộc đơn vị nào?
Câu hỏi B: Tại thời điểm chốt đối chiếu, nguồn và đích đã biết phiên bản nào
           của lịch sử có hiệu lực ngày 15/07?
~~~

Hai câu hỏi khác nhau. Khi so một bản trích trước hồi tố với một bản trích sau hồi tố, phải nêu sự khác biệt phiên bản; không gán tất cả chênh lệch là đồng bộ sai.

### 3.3. Đích có thể có hình dạng khác nguồn

Một nguồn có hai time slice, đích có thể lưu một đối tượng nhân viên và nhiều dòng lịch sử hoặc nhiều infotype liên quan. Một message có thể mang nhiều người; một người có thể sinh nhiều message hoặc nhiều đối tượng đích.

Do đó cần một **mô hình so sánh chuẩn của nghiệp vụ**. Ví dụ:

~~~text
CanonicalPerson:
  person_key

CanonicalAssignmentSlice:
  person_key
  employment_key_nếu_có
  effective_start
  effective_end_inclusive
  company
  unit
  cost_center
  time_approver

CanonicalEmploymentState:
  person_key
  employment_key_nếu_có
  effective_date
  normalized_employment_state
~~~

Đây là schema giảng giải để đối chiếu, không phải entity/API hoặc cấu trúc bảng SAP mặc định. Tên trường thực tế, khóa và quan hệ phải lấy từ thiết kế đã được phê duyệt.

Không ép số dòng vật lý của nguồn và đích bằng nhau nếu mô hình lưu trữ khác. Phải chứng minh phép quy đổi về cùng grain không làm mất hoặc nhân đôi ý nghĩa nghiệp vụ.

## 4. Đối chiếu định danh theo nhiều tầng

### 4.1. Người, việc làm, tài khoản và lịch sử là các tầng khác nhau

| Tầng | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| Người tự nhiên | Cùng một người xuyên các sự kiện | Tên giống nhau thì ghép cùng người |
| Employment/assignment theo sản phẩm | Quan hệ việc làm/ngữ cảnh định danh | Mọi lần đổi đơn vị đều tạo employment mới |
| Tài khoản đăng nhập | Định danh truy cập | Username là khóa bất biến của người |
| Bản ghi lịch sử | Một phiên bản/time slice của dữ liệu | Hai record nghĩa là hai nhân viên |
| Đối tượng đích | PERNR hoặc khóa đích theo tích hợp | Mã nguồn luôn bằng mã đích |
| Sự kiện/chứng từ | TD-07, DC-07, OT-07 và chứng từ | Mã message mới đồng nghĩa sự kiện nghiệp vụ mới |

Trong Employee Central, person ID, user ID và username có mục đích khác nhau; một người có thể gắn nhiều user ID trong các ngữ cảnh employment. Username không nên được dùng thay cho mọi khóa nghiệp vụ. Xem [Differentiating Between Person ID, User ID, and User Name](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/differentiating-between-person-id-user-id-and-user-name-in-employee-central?locale=en-US&source=redirect).

Không áp nguyên mô hình “một người–một employment” cho mọi tenant. HR-07 chỉ yêu cầu chắc chắn một NV-07 và hai khoảng phân công đã cho. Nếu cần nghiệm thu số employment vật lý, phải có mapping và kỳ vọng employment riêng; không suy ra chỉ từ bảng A/B của đề.

### 4.2. Lập bảng nối khóa có nguồn gốc

Mẫu dưới đây cần điền bằng định danh thật của môi trường thử:

| Mã nghiệp vụ | Vai trò | Trường/giá trị nguồn | Trường/giá trị đích | Bằng chứng mapping |
|---|---|---|---|---|
| NV-07 | Người | Cần xác nhận | Cần xác nhận | Quy tắc/crosswalk đã duyệt |
| U-07 | Đăng nhập | Cần xác nhận | Account ứng dụng nếu có | Account mapping |
| NV-07/A | Khoảng phân công A | Khóa history/time slice | Khóa hoặc tập record tương ứng | Effective-date mapping |
| NV-07/B | Khoảng phân công B | Khóa history/time slice | Khóa hoặc tập record tương ứng | Effective-date mapping |
| TD-07 | Sự kiện tuyển | Mã sự kiện/nghiệp vụ | Tham chiếu hoặc cơ chế nhận diện | Quy tắc chống trùng |
| DC-07 | Sự kiện điều chuyển | Mã sự kiện/nghiệp vụ | Tham chiếu hoặc cơ chế nhận diện | Quy tắc cập nhật |

Không tự điền một PERNR minh họa rồi dùng như kết quả đã thu. Nếu đích không lưu mã quyết định trực tiếp, cần cách truy vết được triển khai, chẳng hạn liên kết request với event và đối tượng ghi; không khẳng định mọi đích có cùng field reference.

Ở một số luồng EC–SAP S/4HANA, SAP có employee key mapping để nối định danh EC và personnel number. Sai hoặc thiếu mapping có thể gây tạo personnel number không mong muốn. Tham khảo [Updating the Employee Key Mapping Table](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/updating-employee-key-mapping-table). Không cập nhật bảng kỹ thuật thủ công chỉ từ ví dụ này.

### 4.3. Kiểm tính duy nhất trước khi join

Với từng loại khóa:

1. Kiểm khóa bắt buộc không rỗng.
2. Kiểm khóa duy nhất ở đúng grain.
3. Kiểm một khóa nguồn nối đúng số đối tượng đích theo thiết kế.
4. Kiểm không có hai người nguồn nối nhầm một người đích.
5. Kiểm không có nhiều đối tượng đích vô cớ cho NV-07.
6. Kiểm mapping không thay đổi chỉ vì phát lại cùng TD-07/DC-07.

Khóa person có thể lặp trong bảng lịch sử; đó không phải duplicate person. Khóa history có thể gồm ngày bắt đầu, sequence hoặc thành phần khác tùy entity. Không tự bỏ thành phần sequence vì thấy các dòng cùng ngày.

Ngược lại, DISTINCT trên person_key có thể che hai đối tượng đích sai cùng bị map về NV-07. Cần vừa kiểm distinct person vừa kiểm số đối tượng/mapping theo grain thực tế.

### 4.4. Không chuẩn hóa định danh làm mất ý nghĩa

Các thao tác sau chỉ được thực hiện nếu hợp đồng dữ liệu cho phép:

- Bỏ số 0 đầu mã.
- Bỏ dấu gạch hoặc ký tự đặc biệt.
- Chuyển chữ hoa/thường.
- Cắt mã theo độ dài đích.
- Đổi kiểu từ text sang number.
- Tự ghép theo họ tên/email.

Ví dụ hai mã text “0007” và “7” có thể khác đối tượng trong một hệ thống. Ép về số rồi join sẽ tạo khớp giả. Với NV-07, giữ nguyên mã nghiệp vụ trong bằng chứng và chỉ quy đổi qua mapping được phê duyệt.

Tên hiển thị, email và nhãn đơn vị có thể dùng hỗ trợ điều tra, không thay cho khóa chính đã thống nhất.

## 5. Lấy hai tập dữ liệu có thể so được

### 5.1. Chọn snapshot theo ngày và lịch sử theo khoảng

Cần ít nhất hai dạng nhìn:

| Dạng | Dùng để chứng minh | Ví dụ HR-07 |
|---|---|---|
| As-of snapshot | Trạng thái tại một ngày | 15/07 thuộc A; 16/07 và 31/07 thuộc B |
| History/range | Toàn bộ khoảng và ranh giới | A kết thúc 15/07, B bắt đầu 16/07 |
| Change set/delta | Thay đổi được chọn trong một lần truyền | DC-07 hoặc correction được lấy từ watermark |
| Processing result | Đích xử lý phiên bản nào | Request, confirmation và readback |

Một as-of record ở 31/07 đúng không chứng minh lịch sử 01/07–15/07 còn nguyên. Một range query trả hai dòng không chứng minh delta được truyền đầy đủ. Đọc đúng dạng dữ liệu cho câu hỏi đang kiểm.

Đối với OData V2 của EC, SAP hỗ trợ tham số ngày hiệu lực như asOfDate hoặc fromDate/toDate; nếu không chỉ định, nhiều truy vấn effective-dated mặc định theo ngày hiện tại. Tham khảo [Effective Dated Query in OData](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/d599f15995d348a1b45ba5603e2aba9b/effective-dated-query-in-odata).

Ví dụ đọc minh họa, chỉ dùng khi đã xác nhận entity, field và quyền:

~~~http
GET https://<api-server>/odata/v2/EmpJob
    ?$format=json
    &$filter=userId eq '<userId-thuc-te-da-map>'
    &$select=userId,startDate,endDate,seqNumber,company,costCenter
    &asOfDate=2026-07-15
~~~

Dòng trên là request đọc để giải thích tham số, không phải kết quả thực thi. Tên trường và khả năng select cần kiểm bằng metadata/release của tenant. U-07 trong đề không được tự thay vào userId khi chưa có mapping. Muốn lấy range, dùng phương án fromDate/toDate phù hợp thay cho asOfDate; không trộn hai phương án trong cùng truy vấn.

### 5.2. Giữ cùng phạm vi và quyền đọc

Ghi các filter ở cả hai bên: NS01, A/B, loại người, active/inactive, ngày hiệu lực, ngày sửa, trạng thái phê duyệt, field được chọn, đường export và actor.

Một technical account bị thiếu quyền field hoặc target population có thể trích thiếu dữ liệu. Một report đang lọc active có thể bỏ nhân viên nghỉ việc dù hồ sơ lịch sử còn ở đích. Cần phân biệt:

~~~text
Không tồn tại ở nguồn
Không được chọn bởi điều kiện trích xuất
Không được trả vì quyền
Đã được trả nhưng chưa truyền
Đã truyền nhưng đích chưa xử lý
Đã xử lý nhưng report không hiển thị
~~~

Không cấp quyền rộng không kiểm soát để giải quyết mọi trường hợp trống. Dùng account đối chiếu được ủy quyền và phạm vi cần thiết; thử quyền người dùng BI ở một bước riêng.

### 5.3. Không bỏ trang hoặc ghép nhầm bản trích

Với API có phân trang, thu đủ các trang theo cơ chế của API và lưu dấu hoàn tất. Số dòng trên trang đầu không phải tổng số kết quả. Với OData V2 SuccessFactors, tài liệu mô tả server-side pagination và liên kết trang kế tiếp; phải xử lý theo loại pagination được hỗ trợ. Xem [Pagination](https://help.sap.com/docs/successfactors-platform/sap-successfactors-api-reference-guide-odata-v2/pagination-12fe2115d865471f9e4b91d55ccfe51a).

Không mặc định snapshot pagination là bản chụp bất biến mọi giá trị của tất cả entity. Cần hiểu phạm vi snapshot, giới hạn thời gian và hành vi cập nhật của công cụ. Khi dữ liệu thay đổi trong lúc lấy nhiều trang, ghi khoảng thời gian trích và dùng cơ chế nhất quán được thiết kế cho luồng.

Bản kê mỗi lần trích nên có:

- Run/extract ID và thời điểm bắt đầu–kết thúc.
- Hệ thống, actor, query/filter và as-of/range.
- Số trang, trạng thái hoàn tất và tổng record thu được.
- Phiên bản mapping và quy tắc chuẩn hóa.
- Danh sách khóa hoặc dấu vết đủ kiểm tra tập khóa.
- Ngoại lệ/trang lỗi/các record bị loại.

Không lưu token hoặc thông tin xác thực vào bản kê. Nếu một trang lỗi, đánh dấu bộ trích chưa hoàn tất; không so một phần rồi kết luận đích thiếu người.

### 5.4. Delta không phải danh sách đầy đủ nhân viên

Delta có thể chỉ chứa người thay đổi, segment thay đổi hoặc hành động cập nhật/xóa theo giao thức. Không lấy số record delta so trực tiếp với 17 người đang làm việc.

CompoundEmployee có các chế độ full/snapshot/delta và những cách xét hiệu lực khác nhau. SAP phân biệt effective-dated delta cho bên nhận xử lý time slice và period-based delta theo kỳ đánh giá. Điều kiện và auditing phải phù hợp. Tham khảo [Effective-Dated and Period-Based Delta Transmission](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/5bb9a5b997a843c88e769a105e4af4d4/effective-dated-and-period-based-delta-transmission).

Đối chiếu tổng thể cần dựng trạng thái kỳ vọng từ baseline hợp lệ cộng các thay đổi được áp dụng đúng, hoặc lấy full snapshot được kiểm soát. Không bù một delta thất bại bằng cách coi toàn bộ dữ liệu không xuất hiện trong delta là đã bị xóa.

## 6. Đối chiếu số lượng: từ tổng đến tập khóa

### 6.1. Không dùng một con số cho mọi tầng

Một lần nhận DC-07 có thể làm tăng số dòng lịch sử nhưng không tăng số người. Một lần phát lại có thể tăng số message kỹ thuật nhưng không được tăng số sự kiện nghiệp vụ đã áp dụng.

| Chỉ tiêu | Grain | Kỳ vọng có thể rút ra từ HR-07 |
|---|---|---|
| Người NV-07 | Người khác nhau | Luôn một người, kể cả sau điều chuyển |
| Phân công NV-07 trong khoảng đã cho | Khoảng nghiệp vụ A/B | Hai khoảng, không hở/chồng |
| Phân công hiệu lực tại 15/07 | Người và ngày | Một, ở A |
| Phân công hiệu lực tại 16/07 hoặc 31/07 | Người và ngày | Một, ở B |
| Người active theo báo cáo | Người/ngày/phạm vi | 17 trước TV-07; 16 sau TV-07 trên bản sao |
| Employment vật lý | Khóa employment theo hệ thống | Cần hợp đồng mapping; đề không cho số kỹ thuật |
| Dòng message/request | Đơn vị truyền/xử lý | Phụ thuộc chia gói, retry, giao thức |
| Dòng infotype/entity đích | Record vật lý | Phụ thuộc mô hình đích |
| Dòng chi trả | Nhân viên/tệp | CHI-07 một NV-07; CHI-RET-07 một 150.000 |

Đừng cộng các chỉ tiêu này. “17 người + 2 assignment” không phải 19 hồ sơ nhân viên.

Nếu bài thực hành dựng mô hình chuẩn với mỗi nhân viên nền có đúng một khoảng trong cửa sổ và NV-07 có hai, tổng dòng phân công chuẩn là 18. Đây chỉ là hệ quả của mô hình chuẩn có điều kiện đó, không phải số dòng API/infotype bắt buộc của HR-07.

### 6.2. Tách bốn tập kết quả

Sau khi map về cùng khóa và kiểm duplicate, chia kết quả thành:

1. **Chỉ có ở nguồn:** cần tìm vì sao chưa có ở đích.
2. **Chỉ có ở đích:** có thể là thừa, ngoài phạm vi, dữ liệu cũ hoặc mapping sai.
3. **Có cả hai nhưng khác trường/trạng thái/khoảng:** đối tượng tồn tại nhưng chưa khớp.
4. **Có cả hai và khớp theo hợp đồng:** đạt phần đã so.

Tổng bằng nhau không loại trừ hai tập đầu. Ví dụ giả lập nguồn có khóa P1/P2, đích có P1/P3: đều hai người nhưng thiếu P2 và thừa P3. Đây là ví dụ nguyên lý, không phải người bổ sung của HR-07.

Với HR-07, phải tìm được cùng NV-07 qua mapping; không chấp nhận một nhân viên đích khác chỉ vì tổng vẫn 17.

### 6.3. Dùng tập khóa thay vì chỉ dùng COUNT

Một cách kiểm có cấu trúc:

~~~text
Bước 1: Đếm record thô và record có khóa rỗng.
Bước 2: Đếm khóa duy nhất tại từng grain.
Bước 3: Kiểm khóa trùng ngoài thiết kế.
Bước 4: Đối chiếu hai tập khóa nguồn/đích.
Bước 5: Với khóa đã khớp, so trạng thái, khoảng ngày và trường.
Bước 6: Đối chiếu tổng theo đơn vị/ngày để phát hiện phân bổ sai.
~~~

Không dùng inner join làm phép so duy nhất: những người không khớp khóa sẽ biến mất khỏi kết quả. Cũng không full outer join trước khi xử lý duplicate, vì nhiều dòng trùng ở hai bên có thể làm kết quả nhân lên.

Mã giả SQL cho dữ liệu trích đã được phép, không phải lệnh chạy trên database SAP:

~~~sql
-- source_person và target_person đã ở cùng grain, cùng phạm vi.
-- Khóa mapping đã xác minh; duplicate đã được tách để xử lý.
SELECT
    COALESCE(s.person_key, t.person_key) AS person_key,
    CASE
      WHEN s.person_key IS NULL THEN 'ONLY_TARGET'
      WHEN t.person_key IS NULL THEN 'ONLY_SOURCE'
      ELSE 'MATCHED_KEY'
    END AS key_result
FROM source_person s
FULL OUTER JOIN target_person t
  ON s.person_key = t.person_key;
~~~

Có khóa khớp mới là đầu vào cho kiểm chi tiết, chưa phải PASS cuối.

### 6.4. Đếm theo ngày hiệu lực

Với end date gồm cả ngày cuối như bảng đề:

~~~text
Bản ghi hiệu lực tại d khi:
  effective_start ≤ d ≤ effective_end_inclusive

Headcount tại d:
  số người khác nhau đủ điều kiện việc làm tại d,
  trong phạm vi tổ chức đang xét.
~~~

Nếu đích dùng khoảng nửa mở [start, end), phải quy đổi ngày cuối trước khi so. A của đề có thể được biểu diễn chuẩn là [01/07, 16/07); B là [16/07, 01/09) trong cửa sổ được cung cấp. Không so end 15/07 với end-exclusive 16/07 rồi báo sai một ngày khi hai biểu diễn cùng ý nghĩa.

Tại ranh giới:

| Ngày | NV-07 thuộc A | NV-07 thuộc B | Số lần tính NV-07 trong tổng |
|---|---:|---:|---:|
| 15/07 | 1 | 0 | 1 |
| 16/07 | 0 | 1 | 1 |
| 31/07 | 0 | 1 | 1 |

Đếm lịch sử của cả tháng mà không lọc hiệu lực sẽ nhìn thấy cả A và B. Không được dùng hai dòng đó để cộng NV-07 hai lần vào headcount cuối tháng.

### 6.5. Tổng 17 chưa chứng minh phân bổ đúng

Đích báo A=10/B=7 ở 31/07 vẫn tổng 17 nhưng sai DC-07; đúng phải A=9/B=8. Cần đối chiếu đồng thời:

- Tổng người khác nhau.
- Số theo từng đơn vị.
- Membership của từng người tại mốc.
- Khoảng chuyển giao của NV-07.
- Quy tắc xử lý một người có nhiều assignment nếu sản phẩm cho phép.

HR-07 không có concurrent assignment được nêu; không tự tạo nó để giải thích việc NV-07 bị tính ở cả hai đơn vị cùng ngày. Với dữ liệu thực có concurrent employment, phải chốt headcount, primary assignment và FTE riêng; đó là yêu cầu thiết kế khác.

## 7. Đối chiếu trạng thái việc làm và trạng thái truy cập

### 7.1. Lập bảng quy đổi trạng thái theo nghĩa nghiệp vụ

Trạng thái không chỉ là chuỗi hiển thị. Nguồn và đích có thể dùng code, picklist, event reason hoặc field khác để biểu diễn employment state. Cần có bảng mapping:

| Nội dung | Cần ghi |
|---|---|
| Field nguồn | Entity, field, code và ý nghĩa |
| Field đích | Đối tượng, field, code và ý nghĩa |
| Quy tắc | Một–một, nhiều code về một nhóm, điều kiện theo event |
| Hiệu lực | Từ ngày nào, có future-dated không? |
| Chủ sở hữu | HR/người duyệt nghiệp vụ xác nhận |
| Hành vi | Được tính active headcount? Được tính lương? Account có bị khóa? |

Không so nhãn “Đang làm” với “Active” bằng phép so text rồi báo sai. Cũng không gộp mọi trạng thái thành active/inactive nếu mất phân biệt cần cho nghiệp vụ.

SAP mô tả employee-status picklist và quan hệ với trạng thái Basic User Data trong [Employee Status Picklist](https://help.sap.com/doc/cc751d98800d414ca72fc4695a9bf3e7/2611/en-US/SF_EC_Master_Impl.pdf#page=117). Dùng đúng code/ý nghĩa của release và cấu hình; không áp một mã kỹ thuật cho mọi hệ thống nhận.

### 7.2. Không suy status code từ sự kiện không tương đương

DC-07 là điều chuyển; không phải một lần tuyển người thứ hai hoặc nghỉ việc. NV-07 vẫn thuộc tập người làm việc của ca tại 15/07, 16/07 và 31/07. Nhưng đề không cung cấp giá trị kỹ thuật emplStatus hay eventReason cụ thể; phải xác nhận mapping.

Ngày 09/07 có 8 giờ phép có lương. Không tự suy rằng hồ sơ employment bắt buộc có một dòng status code P đúng ngày đó: absence/time record và employment status là hai đối tượng cần xem theo cấu hình. Kiểm phép ở đúng đối tượng thay vì tạo status giả để làm số giờ khớp.

Tương tự, PAY-LAP không duyệt được tệp là kiểm quyền/phân tách nhiệm vụ; không phải nhân viên có employment status không hợp lệ.

### 7.3. Future-dated và current state

DC-07 duyệt 13/07 nhưng hiệu lực 16/07:

- Dữ liệu future B có thể đã được truyền và lưu trước 16/07 nếu luồng hỗ trợ.
- As-of 15/07 vẫn phải thấy A.
- Từ 16/07 trong phạm vi đã cho phải thấy B.
- Không dùng ngày duyệt 13/07 làm ngày kết thúc A.
- Không chỉ nhìn hồ sơ “today” để kết luận hai ngày lịch sử đúng.

TV-07 cũng phải kiểm trước và sau mốc hiệu lực trên bản sao. Việc quyết định nghỉ việc đã tồn tại ở nguồn trước 01/09 không có nghĩa active headcount trước mốc đã phải giảm.

### 7.4. Nghỉ việc không đồng nghĩa xóa người

Trong TV-07 từ 01/09:

| Chỉ tiêu | Kỳ vọng |
|---|---|
| Active headcount NS01 | Giảm từ 17 xuống 16 |
| Phân công active của NV-07 trong nhánh nghỉ việc | Không còn được tính active sau mốc |
| Hồ sơ/lịch sử NV-07 | Còn để vai trò lưu trữ đọc đúng phạm vi |
| Tài khoản U-07 | Đăng nhập và giao dịch bị chặn |
| Chi phí/lương đã ghi đúng | Được giữ để đối chiếu, không tạo lương mới |

Một báo cáo all-history vẫn tìm thấy NV-07 sau nghỉ việc có thể là đúng. Một report active không có NV-07 cũng có thể đúng. Phải nêu population trước khi so số.

Một field inactive trong EC chưa chứng minh mọi ứng dụng đích đã khóa đăng nhập. Kiểm account mapping, truyền trạng thái và hành vi truy cập thực tế theo kiến trúc triển khai. Nếu một app vẫn cho giao dịch sau hiệu lực TV-07, ghi riêng lỗi truy cập dù dữ liệu employment đã đúng.

### 7.5. Mẫu đối chiếu trạng thái tại các mốc

| Nhánh và ngày | Membership của NV-07 | Active headcount kỳ vọng | Kiểm bổ sung |
|---|---|---:|---|
| Ca gốc, 15/07 | A | 17 | Không kích hoạt sớm B |
| Ca gốc, 16/07 | B | 17 | A không còn hiệu lực cùng ngày |
| Ca gốc, 31/07 | B | 17 | Không đếm hai time slice |
| Bản sao TV-07, trước hiệu lực | Theo khoảng B được cung cấp | 17 | Quyết định future chưa giảm sớm |
| Bản sao TV-07, từ 01/09 | Nghỉ việc theo TV-07 | 16 | U-07 bị chặn, lịch sử còn |

Không tự kết luận trạng thái của nhánh không có TV-07 sau 31/08; phải có dữ kiện tiếp theo nếu mở rộng phạm vi thời gian đó.

## 8. Đối chiếu trường dữ liệu sau ánh xạ

### 8.1. Lập danh mục trường có chủ sở hữu

Mỗi trường quan trọng cần quy định nguồn chuẩn và cách so:

| Nhóm trường | Kỳ vọng nghiệp vụ HR-07 | Lưu ý |
|---|---|---|
| Người | NV-07 qua mapping đã xác minh | Không ghép bằng họ tên |
| Login | U-07 theo account mapping | Không đồng nhất với person key |
| Công ty | NS01 ở cả hai khoảng | Không suy thêm company code/controlling area chưa cho |
| Đơn vị | A rồi B theo ngày | So code được map, không chỉ nhãn |
| Cost center | CC-A rồi CC-B | Phải tồn tại và hợp lệ trong ngữ cảnh đích |
| Người duyệt công | QL-A rồi QL-B | Không tự coi là field line manager nếu chưa map |
| Ngày bắt đầu/kết thúc | 01/07–15/07, 16/07–31/08 | Chú ý inclusive/exclusive |
| Sự kiện | TD-07, DC-07 theo cơ chế tham chiếu | Không bắt đích có field không được thiết kế |
| Employment state | Theo mapping và ngày hiệu lực | Không suy từ status message |
| Dữ liệu công | TS-A/TS-B và OT-07 theo trạng thái duyệt | Không trộn vào số record master |
| Phân bổ chi phí | A/B và hồi tố về A | Xác nhận bằng dữ liệu/chứng từ có thẩm quyền |

Trường nào không nằm trong hợp đồng truyền phải được ghi là ngoài phạm vi của luồng, không tự thêm vào payload hoặc kết luận “thiếu” vì không thấy ở đích.

### 8.2. So code và ý nghĩa, không chỉ label

Có thể nguồn dùng code tổ chức khác đích. Kết quả đạt khi phép mapping được duyệt dẫn đến đúng đối tượng đích, đúng đơn vị và hiệu lực. Không bắt buộc mã ký tự phải giống nhau nếu tích hợp có quy tắc chuyển đổi.

Với cost center, cần kiểm:

1. Mã chuẩn hoặc mapping source–target.
2. Ngữ cảnh công ty/tổ chức hạch toán cần thiết của đích.
3. Khoảng hiệu lực của đối tượng chi phí.
4. Trạng thái sử dụng theo nghiệp vụ.
5. Liên kết của phân công NV-07 đúng ngày.

NS01 là công ty giả lập trong đề; mã controlling area hoặc company code SAP kỹ thuật chưa được cho. Không tự gán giá trị để lấp chỗ trống. Ghi cần map theo cấu hình môi trường thử.

Hai cost center cùng nhãn “B” không phải chắc chắn cùng đối tượng. CC-B tồn tại hôm nay cũng chưa chứng minh hợp lệ cho ngày 16/07.

### 8.3. Phân biệt thiếu field, null, rỗng và yêu cầu xóa

Khi truyền incremental, field không có trong message có thể nghĩa là “không thay đổi”, không phải “xóa”. Một giá trị null, chuỗi rỗng hoặc action delete có thể mang nghĩa khác nhau theo API/adapter.

| Giá trị quan sát | Câu hỏi cần trả lời |
|---|---|
| Không có field trong delta | Field không đổi, không được chọn, không có quyền hay không được hỗ trợ? |
| Null | Không biết/chưa có hay yêu cầu clear theo giao thức? |
| Chuỗi rỗng | Giá trị hợp lệ, clear hay lỗi dữ liệu? |
| Giá trị mặc định đích | Có được phép default và ai xác nhận? |
| Hành động xóa | Xóa field, time slice hay cả đối tượng nào? |

Không có một cách xử lý null chung cho mọi trường. Hợp đồng phải ghi rõ để bên nhận không xóa nhầm manager/cost center khi delta chỉ truyền trường thay đổi.

Trong MAP-07, không được dùng default CC-A cho CC-B bị thiếu. Đây là quy tắc rõ của ca, không phải trường tùy chọn có thể tự bù.

### 8.4. Chuẩn hóa có kiểm soát

Cho phép chuẩn hóa để so ý nghĩa, nhưng phải giữ raw value đủ điều tra:

- Ngày dạng YYYY-MM-DD thay vì chuỗi theo locale.
- Timestamp theo timezone rõ; giữ offset hoặc thông tin chuyển đổi.
- Mã code theo bảng mapping phiên bản đã duyệt.
- Kiểu boolean/enum theo nghĩa, không so nhãn dịch.
- Decimal theo quy tắc nghiệp vụ; không dùng số thực thiếu kiểm soát để so tiền.
- Text chỉ trim/case-fold khi hợp đồng cho phép.

Ngày hiệu lực là date-only phải giữ nghĩa ngày địa phương của hệ thống. Không tự đổi 16/07 thành 15/07 chỉ vì parse thành UTC rồi hiển thị lại. Với HR-07, yêu cầu nghiệp vụ chuyển từ 00:00 ngày 16/07 giờ Việt Nam; cách biểu diễn kỹ thuật phải được chứng minh nhất quán.

Không đặt tolerance một ngày hoặc bỏ qua cost center để làm bảng so khớp. Với trường khóa, trạng thái và ranh giới hiệu lực của ca, yêu cầu phải khớp ý nghĩa đã quy định.

### 8.5. Quan hệ cũng là dữ liệu cần kiểm

NV-07 có thể đúng company và cost center nhưng sai người duyệt công. Nếu QL-A vẫn là approver của phần B do quan hệ chưa cập nhật, tác động workflow vẫn sai.

Cần kiểm quan hệ tại đúng grain và ngày:

~~~text
01/07–15/07:
  NV-07 → A → CC-A
  Công thuộc A → QL-A

16/07–31/08:
  NV-07 → B → CC-B
  Công thuộc B → QL-B
~~~

Đây là quan hệ nghiệp vụ của đề. Hệ thống có thể thực hiện bằng job relationship, workflow rule hoặc đối tượng Time khác. Không ghi “managerId phải là QL-B” nếu cấu hình dùng một quan hệ duyệt công riêng.

## 9. Kiểm tính liên tục của khoảng hiệu lực

### 9.1. Ba lỗi cần phân biệt

| Lỗi | Ví dụ sai của bản sao | Hệ quả |
|---|---|---|
| Hở ngày | A hết 14/07, B từ 16/07 | 15/07 không có phân công hợp lệ |
| Chồng ngày | A đến 16/07, B từ 16/07, cả hai inclusive | 16/07 có hai phân công ngoài thiết kế |
| Sai ranh giới | B từ 13/07 theo ngày duyệt | Chuyển chi phí/quyền sớm ba ngày |

Không sửa bằng cách chỉ lấy record có start date lớn nhất rồi giấu lỗi lịch sử. Phải kiểm toàn bộ khoảng trong cửa sổ được giao.

### 9.2. Thuật toán kiểm khoảng đơn giản

Áp dụng cho mô hình chuẩn một phân công hợp lệ mỗi ngày của HR-07:

~~~text
Với NV-07:
  Sắp xếp theo effective_start.
  Kiểm start ≤ end cho mỗi khoảng.
  Kiểm khoảng đầu bắt đầu 01/07.
  Kiểm khoảng A đúng 01/07–15/07 và dữ liệu A/CC-A/QL-A.
  Kiểm khoảng B đúng 16/07–31/08 và dữ liệu B/CC-B/QL-B.
  Với end inclusive:
    next.start phải bằng previous.end + 1 ngày.
  Kiểm không có khoảng thứ ba trùng ngoài thiết kế.
  Đọc lại as-of tại 15/07, 16/07 và 31/07.
~~~

Nếu mô hình đích có nhiều bảng/infotype, cần ghép đúng lớp liên quan trước khi áp dụng. Không coi các bảng khác thuộc cùng người là assignment trùng.

Nhiều entity EC có cơ chế effective dating và end date được hệ thống tính. Khi ghi bằng API phải theo quy tắc entity, không tự gửi mọi end date trong schema minh họa. Tham khảo [Effective Dating](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/d599f15995d348a1b45ba5603e2aba9b/95fbd901727d4f25b740a0c69f01b1be.html?locale=en-US). Bài này hướng dẫn đối chiếu, không cung cấp lệnh upsert.

### 9.3. Giữ lịch sử khi đọc trạng thái hiện tại

Tại 31/07, snapshot NV-07 phải thuộc B. History trong phạm vi vẫn phải có A. Nếu đích ghi đè A bằng B trên một bản ghi duy nhất mà không giữ/khôi phục lịch sử theo yêu cầu của luồng, không thể đối chiếu chi phí ngày công gốc 14/07 một cách đáng tin.

Tuy nhiên, không phải mọi đích đều lưu full history giống nguồn. Nếu đích được thiết kế chỉ nhận trạng thái hiện tại, phải xác định nơi cung cấp lịch sử cho payroll/hồi tố và giới hạn nghiệm thu của đích đó. Không tuyên bố đã đối chiếu hai khoảng ở một đích không có khả năng lưu hoặc truy vấn chúng.

Với HR-07, chuỗi nghiệp vụ cần truy được hai khoảng đến chi phí; nếu kiến trúc không cung cấp bằng chứng đó, ghi khoảng trống thiết kế trước khi chốt nghiệm thu.

## 10. Theo dõi từ lần truyền đến kết quả ghi ở đích

### 10.1. Xây chuỗi bằng chứng theo đối tượng nghiệp vụ

Một lần đồng bộ cần nối được:

~~~text
NV-07 và sự kiện TD-07/DC-07
    → phiên bản dữ liệu nguồn đã được duyệt
    → lần trích/run
    → message/request hoặc nhóm message liên quan
    → kết quả chuyển đổi và tiếp nhận
    → kết quả xử lý nghiệp vụ ở đích
    → định danh và time slice đã ghi ở đích
    → bảng đối chiếu nguồn–đích
~~~

Correlation ID, message ID và request ID hỗ trợ truy vết nhưng không tự là khóa chống trùng nghiệp vụ. Một lần retry có thể dùng message ID mới trong khi vẫn là cùng DC-07. Một message cũng có thể chứa nhiều nhân viên, nên cần biết kết quả riêng của NV-07.

Nếu luồng không cung cấp đầy đủ các loại ID trong sơ đồ, ghi cơ chế truy vết thực tế. Không bịa tên trường hay số log; chỉ cần bằng chứng đủ nối sự kiện và đối tượng bị ảnh hưởng.

### 10.2. Hiểu đúng trạng thái monitor

Trong Employee Central Data Replication Monitor, SAP mô tả các trạng thái như Successful, Pending, Failed; Awaiting processing chỉ được hỗ trợ trong một số tích hợp tiêu chuẩn nhất định. Phải xem đúng replication content type, target system và bản ghi liên quan. Tham khảo [Data Replication Monitor Result Table](https://help.sap.com/docs/successfactors-employee-central/using-data-replication-monitor/data-replication-monitor-result-table?q=%22replication+target+system%22).

Áp dụng khi kiểm:

| Bằng chứng | Có thể chứng minh | Chưa tự chứng minh |
|---|---|---|
| Nguồn đã duyệt | Thay đổi được chấp nhận ở nguồn | Đã được trích và xử lý ở đích |
| HTTP/transport thành công | Tầng nhận đã chấp nhận theo giao thức | Mọi record nghiệp vụ đã ghi đúng |
| Message vào staging | Dữ liệu đã đến nơi chờ xử lý | Đã cập nhật master data |
| Monitor successful cho đúng lần/đích | Kết quả xử lý theo cơ chế xác nhận của tích hợp | Mọi field/mapping đáp ứng hợp đồng nghiệp vụ |
| Readback đúng khóa, trường, ngày | Dữ liệu hiện đọc được ở đích theo phạm vi | Mọi đích khác và mọi phiên bản đều khớp |
| Chứng từ chi phí đúng | Tác động kế toán trong phạm vi đã kiểm | Truy cập người dùng đã được thu hồi đúng |

Không phủ nhận ý nghĩa của Successful; dùng nó cùng readback để đóng đủ tiêu chí. Cũng không gọi một message “thất bại” chỉ vì chưa có confirmation khi hệ thống còn đang xử lý hợp lệ; ghi rõ pending và thời gian chờ theo lịch vận hành thực tế.

Trong luồng EC → SAP S/4HANA được SAP mô tả, dữ liệu có thể qua staging rồi chương trình xử lý cập nhật infotype và gửi confirmation. Đây là lý do phải phân biệt tiếp nhận với ghi nghiệp vụ. Xem [Process Flow of Employee Data Replication from Employee Central](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/process-flow-of-employee-data-replication-from-employee-central?locale=en-US&state=PRODUCTION&version=2605).

### 10.3. Giữ manifest và ngoại lệ theo từng đối tượng

Không chỉ lưu “job tổng thành công 99%”. Cần biết NV-07 nằm trong phần thành công, lỗi hay chưa xác nhận. Nếu job gồm nhiều đối tượng, tách ít nhất:

- Đã được chọn ở nguồn.
- Đã trích đủ và tạo request.
- Đích đã tiếp nhận.
- Đích xử lý thành công.
- Lỗi cần sửa.
- Đang chờ/không có xác nhận.
- Bỏ qua có chủ đích theo quy tắc được duyệt.

Các số chỉ được cộng nếu các nhóm cùng grain, cùng run và loại trừ nhau. Không cộng số người thành công với số message lỗi. Không coi retry hai lần là hai nhân viên nguồn.

Mẫu cân đối có thể dùng khi hợp đồng đã phân nhóm rõ:

~~~text
Tập đối tượng nguồn được chọn
  = tập xử lý thành công
    ∪ tập lỗi còn mở
    ∪ tập đang chờ
    ∪ tập bỏ qua được phê duyệt

Các tập trên phải loại trừ nhau theo cùng khóa và phiên bản.
~~~

“Bỏ qua được phê duyệt” không được dùng làm nhãn mặc định cho lỗi chưa hiểu. Mỗi đối tượng bị loại cần lý do có thể kiểm tra.

## 11. Xử lý và đối chiếu MAP-07

### 11.1. Tái hiện đúng nguyên nhân

Trong nhánh MAP-07, nguồn có DC-07 với CC-B nhưng đích thiếu CC-B. Bộ bằng chứng trước sửa cần có:

| Điểm kiểm | Bằng chứng cần thu |
|---|---|
| Nguồn | DC-07 đã duyệt, ngày hiệu lực 16/07, B và CC-B |
| Mapping | Quy tắc chuyển CC-B sang đối tượng đích |
| Đích | Đối tượng CC-B chưa có trong ngữ cảnh/hiệu lực cần dùng |
| Xử lý | Request và thông báo lỗi thực tế liên quan tới thiếu tham chiếu |
| Master NV-07 | Trạng thái ghi được/chưa ghi được; có cập nhật một phần không |
| Lương | NV-07 đang bị chặn chốt theo ca |
| Chi phí | Không có cách bù toàn tháng sang CC-A |

Không tự đặt mã lỗi SAP kỹ thuật cho MAP-07. MAP-07 là mã ngoại lệ của đề; log thực tế phải được ghi nguyên nội dung thích hợp trong kho bằng chứng.

Một hệ thống có thể giữ trạng thái trước đó, staging lỗi hoặc một phần dữ liệu khác tùy giao dịch và tích hợp. Phải đọc lại để biết thực tế; không tự nói lỗi này luôn rollback mọi bảng hoặc luôn không tạo gì.

### 11.2. Sửa theo đúng quan hệ phụ thuộc

Trình tự của ca:

~~~text
Giữ hold của NV-07
  → sửa/đồng bộ dữ liệu chủ CC-B đúng nơi sở hữu
  → đọc lại CC-B ở đích, kiểm ngữ cảnh và hiệu lực
  → phát lại DC-07 theo cơ chế hỗ trợ
  → chờ kết quả xử lý và xác nhận đúng lần
  → đọc lại NV-07 và hai khoảng A/B
  → kiểm không trùng, không fallback
  → HR + kế toán xác nhận
  → mở chặn theo quy trình
~~~

Chỉ nhìn CC-B xuất hiện trên màn hình chưa đủ; cần nó hợp lệ tại ngày phân công sử dụng. Chỉ thấy monitor xanh cũng chưa đủ nếu mapping vẫn gắn CC-A. Chỉ thấy snapshot B đúng cũng chưa đủ nếu lịch sử A bị mất.

Không sửa trực tiếp master NV-07 ở đích để che lỗi trong mapping rồi bỏ qua luồng. Cách đó có thể làm một bản trích tạm khớp nhưng lần đồng bộ sau ghi đè trở lại. Nếu có ngoại lệ sửa tại đích được phê duyệt trong vận hành, phải ghi rõ quyền sở hữu, tác động và cách đưa hai bên về trạng thái nhất quán.

### 11.3. Bộ kiểm sau phát lại

| Kiểm | Kỳ vọng |
|---|---|
| Định danh | Vẫn cùng một NV-07 qua mapping |
| Tuyển | TD-07 không tạo thêm người/PERNR ngoài thiết kế |
| Phân công A | 01/07–15/07, A, CC-A, QL-A |
| Phân công B | 16/07–31/08, B, CC-B, QL-B |
| Ranh giới | Không hở/chồng tại 15/07–16/07 |
| As-of | 15/07 A; 16/07 và 31/07 B |
| Tổng người | 17 trước TV-07; không tăng do replay |
| Trạng thái xử lý | Đúng request/đích đã hoàn tất hoặc xác nhận tương ứng |
| Hold | Giữ đến khi HR+kế toán ký |
| Lương/chi phí | Không tính cả tháng A hoặc tạo lương trùng |

Kế toán cần xác nhận không chỉ tồn tại CC-B mà chi phí đúng ngữ cảnh. HR cần xác nhận không chỉ đúng cost center mà đúng quyết định, người và thời gian.

## 12. Phát lại, sửa hồi tố và quản lý phiên bản

### 12.1. Idempotency phải được kiểm ở nghiệp vụ

Với HR-07:

~~~text
Áp dụng TD-07 lần đầu: một nhân viên.
Phát lại TD-07 cùng mã/nội dung: vẫn một nhân viên.

Áp dụng DC-07: có đúng hai khoảng nghiệp vụ A/B.
Phát lại DC-07 cùng mã/nội dung: không sinh thêm khoảng ngoài thiết kế.
~~~

Kiểm số lượng, tập khóa, mapping và giá trị trước/sau. Không chỉ kiểm log có ghi “duplicate ignored”; dữ liệu đích mới chứng minh không nhân đôi.

Không khẳng định mọi API/SAP integration tự bảo đảm exactly-once cho mọi đối tượng. Cơ chế chống trùng có thể dựa trên khóa upsert, event reference, bảng xử lý, phiên bản hoặc logic riêng. Phải xác nhận cơ chế thực tế trước khi chạy replay.

### 12.2. Cùng mã nhưng khác nội dung là một trường hợp khác

Đề chỉ quy định cùng mã và cùng nội dung không tạo trùng. Nếu DC-07 bị gửi lại với nội dung khác, cần quy tắc phiên bản/correction rõ:

- Có được chấp nhận như correction không?
- Ai phê duyệt và nguồn nào có quyền thay đổi?
- Phiên bản nào mới hơn?
- Bản cũ đến muộn có được phép ghi đè không?
- Audit thể hiện thay đổi và kết quả nào?

Không tự thiết kế “cùng mã thì bỏ qua mọi nội dung” hoặc “message cuối đến thắng” làm quy tắc mặc định. Cả hai có thể làm mất thay đổi hợp lệ hoặc đưa dữ liệu cũ trở lại.

Đối chiếu một bản nguồn mới với một đích chưa nhận phiên bản đó phải ghi “chưa xử lý phiên bản mới”, không chỉ ghi “khác field” mà thiếu nguyên nhân thời gian.

### 12.3. Watermark và retry không được bỏ sót đối tượng lỗi

Nếu dùng delta, lưu watermark truy vấn cùng trạng thái xử lý từng đối tượng. Không tiến mốc rồi làm mất đường phát lại của NV-07 đang lỗi MAP-07.

Cách thiết kế có thể là hàng đợi retry bền vững, checkpoint theo đối tượng hoặc cơ chế reprocessing của sản phẩm. Bài không bắt buộc một cách duy nhất. Tiêu chí là:

- Không mất đối tượng khi một phần batch thành công.
- Không phát lại tạo đối tượng trùng.
- Có thể xác định phiên bản nguồn đã áp dụng.
- Có thể khôi phục và đối chiếu sau lỗi.
- Không gán timestamp xử lý đích thay cho watermark nguồn một cách tùy tiện.

Nếu một full load sửa được sự thiếu dữ liệu, vẫn cần ghi nguyên nhân delta bỏ sót và tác động; không chỉ chạy full định kỳ để che một cơ chế checkpoint sai.

### 12.4. Hồi tố OT-07: ngày công gốc khác ngày duyệt

OT-07 có các mốc riêng:

| Mốc | Ý nghĩa |
|---|---|
| 14/07 | Ngày làm 2 giờ OT, thuộc khoảng A/CC-A |
| 05/08 | QL-A xác nhận phiếu bị bỏ sót |
| 06/08 | HR duyệt qua quy trình hồi tố; ghi chênh 150.000 |
| 07/08 | BK-RET-07 để đối chiếu khoản trả bổ sung |

Không lấy trạng thái phân công hiện tại B trong tháng 8 để gán chi phí của công ngày 14/07 sang CC-B. Không dùng ngày duyệt làm ngày làm việc gốc.

Đối chiếu nguồn–đích cần nối OT-07 tới NV-07, ngày công, số giờ, trạng thái duyệt và khoảng phân công gốc. QL-A xác nhận lịch sử không kéo theo việc được cấp lại quyền quản lý current profile. Việc quyền current bị thu hồi không làm thay đổi lịch sử NV-07/A.

Sau phát lại OT-07, RET-07 vẫn chỉ có chênh 150.000, JL-RET-07 vẫn một khoản 150.000 về CC-A. L-07 vẫn khóa và 9.700.000. Nếu có message kỹ thuật mới, nó không được biến thành khoản trả bổ sung thứ hai.

## 13. Nối đối chiếu nhân sự tới chi phí

### 13.1. Đường truy vết cần chứng minh

Đối với SAP Functional, bộ đối chiếu nên nối:

~~~text
NV-07
  → phân công theo ngày
  → bảng công/OT đã duyệt
  → kết quả lương hoặc chênh hồi tố
  → chứng từ chi phí theo cost center
  → khoản phải trả/cấn trừ
  → tệp chi và bằng chứng ngân hàng thuộc phạm vi
~~~

Không phải field nào ở nguồn HR cũng đi thẳng tới sổ cái. Cần dùng khóa/cơ chế liên kết của hệ thống thực tế. Nếu không có reference trực tiếp giữa một cặp đối tượng, trình bày phép đối chiếu trung gian đủ chứng cứ, không tự invent field liên kết.

### 13.2. Điểm kiểm tháng 7

| Đầu vào/kết quả | Tính/đối chiếu |
|---|---|
| TS-A | (80 + 8) × 50.000 = 4.400.000 |
| TS-B | 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000 |
| L-07 | 4.400.000 + 5.300.000 = 9.700.000 |
| JL-07-A | Nợ chi phí CC-A/Có lương phải trả 4.400.000 |
| JL-07-B | Nợ chi phí CC-B/Có lương phải trả 5.300.000 |
| OFF-07 | Nợ lương phải trả/Có tạm ứng 1.000.000 |
| BK-07 | Nợ lương phải trả/Có tiền gửi 8.700.000 ngày 03/08 |

Nếu đối chiếu master data đạt nhưng JL-07-A là 9.700.000 và JL-07-B bằng 0, chuỗi nghiệp vụ vẫn trượt. Cần tìm nơi phân bổ bị sai, không đổi HR master đúng thành sai để khớp chứng từ.

Không tính 184 giờ đều là giờ thực làm rồi cộng thêm 8 giờ phép; 184 đã gồm 176 giờ thực làm và 8 giờ phép. Sai cách hiểu công sẽ tạo chênh lương dù master data đồng bộ đúng.

### 13.3. Hai cách nhìn sau hồi tố

| Cách nhìn | Kỳ/phạm vi | Chi phí |
|---|---|---:|
| Theo kỳ ghi sổ | Tháng 7 | 9.700.000 |
| Theo kỳ ghi sổ | Tháng 8, chỉ JL-RET-07 của ca | 150.000 |
| Theo tháng làm việc, sau hồi tố | CC-A của công tháng 7 | 4.550.000 |
| Theo tháng làm việc, sau hồi tố | CC-B của công tháng 7 | 5.300.000 |
| Cùng phạm vi chứng từ | Tổng | 9.850.000 |

Không sửa tháng ghi sổ của JL-RET-07 về tháng 7 chỉ để hai layout cùng một dòng. Hai cách nhìn dùng chiều thời gian khác nhau nhưng tổng cùng phạm vi phải bằng nhau.

Về dòng tiền: CHI-07 8.700.000 + CHI-RET-07 150.000 = 8.850.000. Cộng ADV-07 đã chi 1.000.000 thành 9.850.000. Sau BK-RET-07 ngày 07/08, lương phải trả và tạm ứng đều bằng 0 trong phạm vi ca. Biên nhận tệp không thay cho bằng chứng BK.

Các phép so chi phí dùng tài khoản được ủy quyền. Không cấp lương cá nhân cho BI-A/BI-AB/BI-0 chỉ để họ kiểm những số này.

## 14. Phân biệt sai đồng bộ với sai quyền và sai báo cáo

### 14.1. Dữ liệu có thể đúng nhưng user không thấy

Nếu U-07 bị chặn B lúc 08:10 trong INC-07, cần tách hai bằng chứng:

1. Dữ liệu phân công ở đích có B/CC-B đúng từ 16/07 hay không, bằng account đối chiếu có quyền.
2. U-07 có scope B để thực hiện đúng nghiệp vụ hay không, bằng phiên của U-07.

Đề cho nguyên nhân INC-07 là thiếu phạm vi B của vai trò mới. Không tạo thêm DC-07 hoặc đổi cost center để sửa lỗi quyền. Sau sửa 09:00, phải có B thành công và A bị chặn. Ngược lại, B thao tác được không chứng minh lịch sử A đã được lưu đúng.

### 14.2. Report có thể lọc sai dù master đúng

Một report ở 31/07 cho A=10/B=7 có thể do:

- Dùng ngày 15/07.
- Lấy first/old assignment thay vì record hiệu lực.
- Join lịch sử sai.
- Dữ liệu đích chưa nhận DC-07.
- Semantic model chưa cập nhật.
- Filter/query khác hợp đồng.

Cần đọc master data và kiểm query/filter trước khi quy lỗi cho tích hợp. Nếu master đã có B đúng nhưng model báo A, lỗi nằm sau tầng master chứ không phải tự động là thiếu message.

### 14.3. Quyền đọc quyết định phạm vi số được thấy

| Account | 15/07 | 16/07 và 31/07 | Sau TV-07 trên bản sao |
|---|---|---|---|
| BI-A | Chỉ A=10 | Chỉ A=9 | Chỉ A=9 |
| BI-AB | A=10, B=7, tổng 17 | A=9, B=8, tổng 17 | A=9, B=7, tổng 16 |
| BI-0 | Không dữ liệu | Không dữ liệu | Không dữ liệu |

BI-A chỉ A=9 không phải bằng chứng toàn công ty chỉ có 9 người. BI-0 không dữ liệu không phải công ty không có nhân viên. Dùng account đối chiếu được phép để xác nhận tồn tại dữ liệu, rồi dùng từng account BI để kiểm phạm vi của chính account đó.

Không gộp số do nhiều user trích mà chưa biết có giao nhau/khác filter. Không lấy tổng của BI-A để thay tổng reconciliation NS01.

Với cả ba account, kiểm drill, liên kết và nội dung export để bảo đảm không lộ lương cá nhân. Một chart tổng hợp đúng số vẫn thất bại nếu đường xuất có salary. Trường hợp này là lỗi kiểm soát truy cập/report, không phải chênh lệch số người đơn thuần.

## 15. Lập bảng chênh lệch có thể xử lý

### 15.1. Ghi từng chênh lệch ở đúng grain

| Trường | Nội dung |
|---|---|
| Reconciliation run | Lần đối chiếu và phạm vi |
| Business key | NV-07 và khóa mapping liên quan |
| Object grain | Person/employment/time slice/field |
| Source version | Snapshot/cutoff/change version |
| Target version | Lần xử lý/đọc lại tương ứng |
| Mốc hiệu lực | Ngày hoặc khoảng đang so |
| Field | Trường hoặc quan hệ khác nhau |
| Raw source/target | Giá trị gốc được phép lưu |
| Normalized expected/actual | Giá trị sau mapping |
| Loại chênh | Thiếu/thừa/trùng/sai trường/sai ngày/sai trạng thái |
| Nguyên nhân | Đã xác minh hoặc chưa xác định |
| Tác động | Công, lương, chi phí, quyền, báo cáo |
| Owner và bước tiếp | Nhóm chịu trách nhiệm, hành động có phê duyệt |
| Recheck | Run sau sửa, kết quả và bằng chứng |

Không sửa trực tiếp giá trị normalized để xóa chênh lệch. Đó là lớp so sánh, không phải nơi chữa dữ liệu nguồn/đích.

### 15.2. Phân loại để chuyển đúng người xử lý

| Chênh lệch | Chẩn đoán ưu tiên | Hành động có căn cứ |
|---|---|---|
| Chỉ có NV-07 ở nguồn | Scope trích, quyền API, lỗi page, run, mapping, đích xử lý | Tìm tầng mất đối tượng |
| Đích có thêm người cho cùng TD-07 | Key mapping, duplicate handling, replay | Xác định đối tượng thừa và quy trình sửa |
| Đủ người nhưng sai đơn vị | Effective date, history join, mapping | Kiểm A/B theo ranh giới |
| B đúng nhưng CC-A | Cost center mapping/default/correction | So raw payload và giá trị đã ghi |
| CC-B không có ở đích | Master-data dependency MAP-07 | Đồng bộ CC-B trước, giữ hold |
| Hồ sơ đúng nhưng U-07 bị chặn B | Scope/app authorization INC-07 | Sửa đúng quyền theo phê duyệt |
| TV-07 đúng ở HR nhưng vẫn login được | Identity/account/session/đích | Chuyển quản trị truy cập; không xóa lịch sử |
| Report sai còn master đúng | Query/as-of/model refresh/filter | Sửa lớp báo cáo phù hợp |
| RET về CC-B | Lấy current assignment thay ngày công gốc | Sửa quy tắc phân bổ/hồi tố |
| Delta đã qua nhưng object lỗi không được retry | Checkpoint/retry handling | Khôi phục đường phát lại không mất/trùng |

Một lỗi có thể cần nhiều nhóm cùng xác nhận. Ví dụ MAP-07 cần HR xác nhận phân công, tích hợp xử lý phụ thuộc, kế toán xác nhận cost center và kết quả phân bổ.

### 15.3. Không đóng lỗi chỉ bằng một ảnh sau sửa

Để đóng MAP-07 cần trước/sau, request liên quan, CC-B hợp lệ, hai khoảng khớp, không trùng và HR+kế toán ký. Để đóng lỗi duplicate cần kiểm tập đối tượng và reference sau xử lý, không chỉ giảm tổng ở một report. Để đóng lỗi status cần as-of và quyền truy cập tương ứng nếu yêu cầu có bao gồm truy cập.

Bản sửa phải giữ lại dữ liệu đúng trước đó. Sau thu hồi/sửa scope, chạy lại ca dương cần giữ và ca âm cần chặn. Sau sửa mapping B, kiểm A lịch sử vẫn còn và OT-07 vẫn phân bổ về CC-A.

## 16. Bộ ca đối chiếu tối thiểu

Bảng này là kế hoạch, chưa có kết quả thực thi:

| Mã | Thao tác/đối chiếu | Kỳ vọng |
|---|---|---|
| D01 | Map NV-07, U-07 và khóa đích | Phân biệt người, login, employment và history; mapping có chứng cứ |
| D02 | Kiểm khóa bắt buộc/duplicate trước join | Không khóa rỗng; không duplicate ngoài thiết kế |
| D03 | So tập khóa người cùng phạm vi NS01 | Không thiếu/thừa sau khi đích xử lý hoàn tất |
| D04 | So nguồn/đích as-of 15/07 | NV-07 ở A/CC-A; duyệt công QL-A theo cơ chế đã map |
| D05 | So as-of 16/07 | NV-07 ở B/CC-B; công B do QL-B |
| D06 | So as-of 31/07 | Vẫn B trong phạm vi ca |
| D07 | So history 01/07–31/08 | Hai khoảng A/B đúng, không hở/chồng |
| D08 | Kiểm date/enum/null mapping | Khớp ý nghĩa, không default sai hoặc xóa nhầm field |
| D09 | MAP-07 trước sửa | Thiếu CC-B tại đích, hold NV-07, không fallback A |
| D10 | MAP-07 sau sửa và replay | CC-B hợp lệ; cùng người; hai khoảng đúng; có xác nhận HR+kế toán |
| D11 | Replay TD-07 cùng mã/nội dung | Không tăng người hoặc đối tượng đích ngoài thiết kế |
| D12 | Replay DC-07 cùng mã/nội dung | Không thêm phân công hoặc mất lịch sử A |
| D13 | Checkpoint khi NV-07 lỗi | Không mất đường retry hoặc báo đã hoàn tất sai |
| D14 | Headcount bằng account đủ phạm vi | 15/07: 10/7/17; 16/07 và 31/07: 9/8/17 |
| D15 | Headcount bằng BI-A/BI-AB/BI-0 | Đúng scope; BI-0 không dữ liệu, không diễn giải thành 0 người |
| D16 | Drill/export bằng các account BI | Không lương cá nhân |
| D17 | INC-07 trước/sau | Dữ liệu và quyền được kiểm riêng; 09:00 B được/A bị chặn |
| D18 | OT-07 và phân công ngày 14/07 | 2 giờ về A; QL-A xác nhận lịch sử, HR duyệt 06/08 |
| D19 | RET-07 và phát lại | Chỉ 150.000 CC-A, không trùng; L-07 không đổi |
| D20 | Chứng từ chi phí theo kỳ và theo tháng làm việc | Tổng cùng phạm vi 9.850.000; phân bổ A 4.550.000/B 5.300.000 |
| D21 | TV-07 trên bản sao sau 01/09 | Active headcount 16; hồ sơ lịch sử còn; U-07 bị chặn |
| D22 | Vai trò lưu trữ đọc lịch sử sau TV-07 | Đúng scope, không sửa/xuất ngoài quyền |

Ca D03 là đối chiếu toàn bộ sau xử lý ổn định, không áp dụng để coi trạng thái lỗi có chủ đích của D09 là thiếu dữ liệu không được giải thích. D09 phải ghi rõ ngoại lệ đang mở và hold. Không gộp kết quả hai trạng thái trước/sau vào cùng một PASS.

## 17. Bài thực hành và tự đối chiếu

### 17.1. Đề thực hành

Lập hồ sơ đối chiếu cho HR-07 từ các dữ kiện dưới đây, không tự nhận đã chạy tenant:

- NS01, giờ Việt Nam, VND; một NV-07, login U-07, tuyển 01/07 theo TD-07.
- DC-07 duyệt 13/07, hiệu lực 16/07: A/CC-A/QL-A 01–15/07; B/CC-B/QL-B 16/07–31/08.
- Cùng mã và nội dung TD-07/DC-07 phát lại không tạo trùng.
- MAP-07: đích thiếu CC-B; giữ hold lương; đồng bộ CC-B, phát lại DC-07, đối chiếu khoảng và HR+kế toán ký trước mở chặn.
- Có 9 người nền A, 7 người nền B chỉ đếm người; không tính lương họ.
- BI-A chỉ tổng A; BI-AB cả hai đơn vị; BI-0 không dữ liệu; cả ba không xem lương cá nhân.
- TV-07 là bản sao độc lập, hiệu lực 01/09; không thêm lương, U-07 bị chặn, vai trò lưu trữ đọc lịch sử.
- L-07 9.700.000 gồm A 4.400.000/B 5.300.000. OT-07 thêm 2 giờ ngày 14/07, QL-A xác nhận 05/08, HR duyệt 06/08; RET-07 150.000 về CC-A. Giữ L-07 khóa; không tạo chi phí/chi trả thứ hai khi replay.
- INC-07 lúc 08:10 ngày 16/07 là thiếu scope B dù tile có; sau sửa 09:00 phiên mới làm B được, A vẫn bị chặn.

Yêu cầu:

1. Viết hợp đồng đối chiếu ngắn: đối tượng, grain, population, ngày hiệu lực, cutoff, quyền đọc và đích.
2. Lập bảng map mã nghiệp vụ NV-07/U-07/hai khoảng vào định danh nguồn–đích. Đánh dấu các giá trị kỹ thuật còn phải xác nhận.
3. Nêu ít nhất ba chỉ tiêu số lượng khác nhau và cách tránh đếm hai record phân công thành hai người.
4. Thiết kế phép so tập khóa có thể phát hiện nguồn và đích cùng số người nhưng thiếu/thừa khác đối tượng.
5. Lập expected snapshot ngày 15/07, 16/07, 31/07 và expected history A/B.
6. Nêu bộ bằng chứng trước/sau MAP-07. Quyết định có được mở hold nếu chỉ thấy monitor successful nhưng chưa có ký xác nhận không.
7. Nêu cách kiểm field CC-B, time approver, status và null/omitted field; không tự suy tên field SAP.
8. Thiết kế replay TD-07/DC-07 và cách kiểm không trùng, không mất lịch sử.
9. Tính headcount từng đơn vị, kết quả từng BI user và giải thích BI-0 không dữ liệu.
10. Nêu cách tách INC-07 khỏi lỗi master data.
11. Giải thích vì sao RET-07 về CC-A dù NV-07 hiện ở B và giữ điểm kiểm chi phí.
12. Trên nhánh TV-07, phân biệt số active person, hồ sơ lịch sử và quyền login.

Nếu chỉ thiết kế, điền kết quả thực tế là CHƯA THỰC HIỆN. Nếu đã được cấp môi trường thử, thu bằng chứng đúng actor và request cho từng ca; không dùng một ảnh mẫu làm kết quả.

### 17.2. Phần tự đối chiếu

**1. Hợp đồng cần cùng phạm vi và thời gian.** Ví dụ chọn NS01, người NV-07 cùng 16 người nền, so person snapshot ở 15/07/16/07/31/07 và history phân công NV-07 trong 01/07–31/08. Ghi cutoff của hai bản trích và trạng thái xử lý của đích. TV-07 thuộc bản sao riêng; không trộn vào ca gốc. Employment và record vật lý chỉ được nghiệm thu theo mapping kỹ thuật bổ sung.

**2. Bảng map không được bịa khóa.** NV-07 là person business key; U-07 là login business code. Hai mã NV-07/A và NV-07/B là nhãn khoảng của đề. Cần xác nhận field person/employment/user/history tại nguồn và khóa đích. Không tự đặt U-07 vào userId hoặc dùng NV-07/B làm assignmentIdExternal. Phải truy ra cùng một người sau DC-07 và replay.

**3. Số người khác số time slice.** Chỉ tiêu cần có: distinct person, số phân công hiệu lực tại một ngày, số khoảng history trong cửa sổ; thêm số record vật lý và message nếu có. NV-07 là một người, hai khoảng, một phân công hiệu lực tại mỗi mốc đã cho. Số employment kỹ thuật chưa thể kết luận từ đề.

**4. So hai tập khóa.** Kiểm duplicate trước, sau đó full outer/set difference: only source, only target, matched. Trong matched so field/status/date. Hai tổng bằng nhau không loại trừ một người thiếu và một người thừa khác. Đếm DISTINCT đơn thuần cũng có thể che lỗi key mapping, nên cần kiểm số đối tượng đích liên kết.

**5. Snapshot và history phải cùng đạt.**

| Ngày | NV-07 | CC | Người duyệt công theo đề |
|---|---|---|---|
| 15/07 | A | CC-A | QL-A |
| 16/07 | B | CC-B | QL-B |
| 31/07 | B | CC-B | QL-B |

History giữ A 01/07–15/07 và B 16/07–31/08. Nếu đích dùng end-exclusive, quy đổi ý nghĩa trước khi so. Ngày duyệt 13/07 không thay ngày hiệu lực 16/07.

**6. MAP-07 chưa đóng chỉ bằng màu xanh.** Trước sửa: nguồn đã có DC-07, đích thiếu CC-B trong ngữ cảnh cần dùng, request/log lỗi, trạng thái master và hold. Sau sửa: CC-B hợp lệ, DC-07 xử lý đúng, readback hai khoảng, không trùng và không fallback; HR+kế toán ký rồi mới mở chặn. Thiếu ký xác nhận thì chưa đủ điều kiện bỏ hold theo đề dù monitor báo successful.

**7. Field phải so theo hợp đồng.** CC-B cần đúng object/mapping, context và validity; time approver là QL-B cho phần B nhưng chưa chắc nằm ở managerId. Status phải map code/meaning theo ngày, không dùng status message. Omitted field trong delta không tự là null/xóa. Giữ raw value và quy tắc normalization; không default CC-A.

**8. Replay không làm tăng đối tượng nghiệp vụ.** Chụp tập khóa/mapping/history trước; gửi lại cùng mã/nội dung theo công cụ hỗ trợ; thu processing result và readback. TD-07 vẫn một người; DC-07 vẫn hai khoảng đúng. Số message tăng do retry không phải lỗi nếu nghiệp vụ không trùng. Cùng mã nhưng nội dung khác cần quy tắc version/correction riêng.

**9. Headcount và quyền.**

| Mốc | A | B | Tổng | BI-A | BI-AB | BI-0 |
|---|---:|---:|---:|---|---|---|
| 15/07 | 10 | 7 | 17 | A=10 | 10/7/17 | Không dữ liệu |
| 16/07 | 9 | 8 | 17 | A=9 | 9/8/17 | Không dữ liệu |
| 31/07 | 9 | 8 | 17 | A=9 | 9/8/17 | Không dữ liệu |
| Sau TV-07 trên bản sao | 9 | 7 | 16 | A=9 | 9/7/16 | Không dữ liệu |

BI-0 không quyền không chứng minh dân số bằng 0. Account đủ quyền xác nhận dữ liệu tồn tại, rồi từng BI user chứng minh scope. Cả ba vẫn phải bị chặn lương cá nhân qua drill/export. Không cho BI-A tổng toàn công ty chỉ vì đó là aggregate.

**10. INC-07 là nhánh quyền đã có nguyên nhân.** Đọc master bằng account đối chiếu để biết phân công có đúng không, đồng thời kiểm thao tác U-07 bằng phiên U-07. Đề cho thiếu scope B; sửa đúng scope được duyệt. Sau 09:00 cần B thành công và A bị chặn. Không thêm người hoặc sửa DC-07 để chữa authorization.

**11. Hồi tố dùng ngày công gốc.** 14/07 thuộc A/CC-A; 2 × 75.000 = 150.000. Ngày xác nhận/duyệt trong tháng 8 không đổi cost center của công gốc. L-07 vẫn 9.700.000; RET-07 chỉ 150.000 CC-A. Theo kỳ ghi sổ tháng 7 là 9.700.000, tháng 8 bổ sung 150.000; theo tháng làm việc sau hồi tố A 4.550.000 và B 5.300.000, tổng 9.850.000. Không cộng lương thường kỳ tháng 8 hoặc 16 người nền.

**12. TV-07 không xóa lịch sử.** Active headcount giảm còn 16 trên bản sao sau hiệu lực. All-history vẫn có NV-07 để vai trò lưu trữ đọc đúng phạm vi. U-07 bị chặn đăng nhập/giao dịch trên các ứng dụng thuộc phạm vi, gồm xử lý phiên theo kiến trúc thực tế. Chỉ một field inactive không thay toàn bộ bằng chứng truy cập.

## 18. Tiêu chí bàn giao và mẫu ghi kết quả

### 18.1. Điều kiện kết luận đối chiếu đạt

Bộ đối chiếu chỉ được kết luận đạt trong phạm vi đã kiểm khi:

- Hai bản trích cùng đối tượng, grain, population, as-of/range và cutoff có thể giải thích.
- Khóa nghiệp vụ được nối với khóa thực tế có nguồn gốc, không ghép theo tên.
- Không có khóa rỗng, duplicate, thiếu hoặc thừa chưa được giải thích/phê duyệt.
- NV-07 vẫn một người; hai khoảng A/B đúng và không hở/chồng.
- Trạng thái việc làm đúng ngày; future event không tác động sớm.
- Trường và quan hệ khớp sau mapping hợp lệ; không default hoặc clear sai.
- MAP-07 có trước/sau, xử lý đúng phụ thuộc và HR+kế toán xác nhận trước mở hold.
- Replay không tạo nhân viên, assignment, bảng lương hoặc khoản chi thứ hai.
- Truy được khoảng phân công đến chi phí; RET-07 giữ CC-A và L-07 không đổi.
- Report đúng số và đúng quyền; no-data do quyền không bị gọi là dân số bằng 0.
- TV-07 được kiểm trên nhánh riêng, giữ lịch sử và chặn U-07.
- Các ca chưa chạy/BLOCKED được ghi rõ; ngoại lệ còn mở có owner và tác động.

Không đặt một ngưỡng “khớp 99%” để bỏ qua sai định danh hoặc sai cost center của NV-07. Nếu tổ chức có tolerance ở trường khác, phải được xác định trước và không trái các checkpoint bắt buộc của HR-07.

### 18.2. Mẫu kết quả đối chiếu

~~~text
RECON_RUN_ID:
PRACTICE_CONTEXT: HR-07
BRANCH_ENVIRONMENT:
SOURCE_SYSTEM_OBJECT:
TARGET_SYSTEM_OBJECT:
PRODUCT_EDITION_RELEASE:
CANONICAL_GRAIN:
POPULATION_FILTERS:
AS_OF_DATE_OR_EFFECTIVE_RANGE:
SOURCE_CUTOFF_EXTRACT_TIME:
TARGET_CUTOFF_READBACK_TIME:
READ_ACTOR_SCOPE:
KEY_MAPPING_VERSION:
FIELD_MAPPING_NORMALIZATION_VERSION:
EXTRACTION_COMPLETENESS:
SOURCE_RAW_COUNT_DISTINCT_COUNT:
TARGET_RAW_COUNT_DISTINCT_COUNT:
DUPLICATE_OR_NULL_KEYS:
ONLY_SOURCE_KEYS:
ONLY_TARGET_KEYS:
MATCHED_KEYS_WITH_DIFFERENCES:
STATUS_DATE_FIELD_DIFFERENCES:
PROCESSING_REQUEST_CONFIRMATION:
BUSINESS_READBACK_EVIDENCE:
PAYROLL_COST_IMPACT_IN_SCOPE:
OPEN_EXCEPTIONS_HOLD_OWNER:
RECHECK_RUN_EVIDENCE:
RESULT: CHUA_THUC_HIEN
HR_CONFIRMATION:
ACCOUNTING_CONFIRMATION:
~~~

Không đưa token, mật khẩu hoặc thông tin ngân hàng thật vào mẫu. Với dữ liệu nhạy cảm, liên kết bằng chứng ở nơi được kiểm soát và chỉ cung cấp phần cần cho người nhận.

### 18.3. Mẫu dòng ngoại lệ MAP-07

~~~text
EXCEPTION: MAP-07
BUSINESS_OBJECT: NV-07 / DC-07
EXPECTED_EFFECTIVE_DATE: 2026-07-16
EXPECTED_TARGET_REFERENCE: CC-B theo mapping đã duyệt
OBSERVED: Cần điền kết quả thực tế, không dùng ví dụ làm bằng chứng
PROCESSING_STATE_REQUEST:
SOURCE_AND_TARGET_EVIDENCE:
PAYROLL_HOLD_STATE:
OWNER_ACTION:
COST_CENTER_READBACK:
DC07_REPLAY_RESULT:
PERSON_KEY_AND_INTERVAL_READBACK:
DUPLICATE_CHECK:
HR_SIGNOFF:
ACCOUNTING_SIGNOFF:
HOLD_RELEASE_REFERENCE:
RECON_RESULT: CHUA_THUC_HIEN
~~~

Bàn giao cần đủ để người khác xác định đối tượng nào đã khớp, phiên bản nào còn chờ, và lý do được phép tiếp tục quy trình. Kết quả kỹ thuật của một lần truyền, kết quả đối chiếu dữ liệu và quyết định mở chặn lương là ba bằng chứng liên quan nhưng phải được ghi riêng.
