# Kích hoạt dữ liệu khi cấu hình yêu cầu

> **Trọng tâm bài học:** Xác định cấu hình aDSO có yêu cầu kích hoạt dữ liệu hay không, rồi chứng minh đúng request đã đưa trạng thái từ cut cũ tới cut cần báo cáo. **Nguyên tắc cốt lõi:** Tách load, activation và đối chiếu nghiệp vụ; giữ quan hệ request, từng khóa và đóng góp theo nhóm thay vì lấy một trạng thái thành công hoặc tổng tiền đúng làm bằng chứng toàn luồng.

## Mục tiêu học tập

- Phân biệt activation định nghĩa, activation dữ liệu Standard và compression của Data Mart.
- Lập hợp đồng cấu hình, scope, thứ tự request, grain và payload trước khi đánh giá cut mới.
- Tính snapshot C0/C1/C2 cùng count, tiền theo currency và nhóm company/department.
- Kiểm chứng xóa số âm, xóa zero, no-op và chuyển nhóm bằng từng signed contribution.
- Phát hiện replay, xung đột, thiếu dữ liệu và sai bù trừ mà không sửa state đầu vào.
- Bàn giao kết luận có điều kiện, tách PASS fixture khỏi runtime, quyền và các đích SAP chưa xác minh.

Một bộ dữ liệu đã được nạp vào aDSO nhưng báo cáo vẫn hiển thị trạng thái cũ. Nhóm vận hành nhìn thấy load request hoàn tất; người dùng nhìn thấy thiếu chứng từ vừa sửa. Hai quan sát ấy có thể cùng đúng nếu cấu hình yêu cầu kích hoạt dữ liệu trước khi báo cáo đọc được trạng thái mới.

Bài này thuộc chương **Lưu dữ liệu bằng aDSO**, trong module **SAP Data Analytics**. Trọng tâm là xác định khi nào phải kích hoạt, hiểu sự thay đổi giữa inbound, active data và bằng chứng delta, rồi đối chiếu kết quả theo chứng từ và nhóm báo cáo. Đầu ra không phải một lần bấm nút thành công mà là hồ sơ chứng minh đúng phạm vi dữ liệu đã được hợp nhất và có thể bàn giao có điều kiện.

**Ranh giới thực hành:** mọi mã nguồn, aDSO, request, số tiền, trạng thái và nhật ký bên dưới đều là giả lập. Không có kết nối SAP, tài khoản, địa chỉ hệ thống hay thông tin xác thực. Không chạy DTP, không kích hoạt request hoặc đối tượng thật, không sửa cấu hình, không xóa hay rollback, không triển khai hoặc phát hành báo cáo. JavaScript chỉ biến đổi dữ liệu trong bộ nhớ. Các nhãn lỗi của mã là hợp đồng bài tập, không phải mã thông báo SAP.

## 1. Trước hết phải biết đang kích hoạt cái gì

### 1.1. Kích hoạt định nghĩa và kích hoạt dữ liệu là hai việc

Khi trao đổi về aDSO, câu “đã activate” cần gắn với đối tượng cụ thể:

| Câu nói | Cần làm rõ | Không được suy ra |
|---|---|---|
| Định nghĩa aDSO đã được kích hoạt | Phiên bản metadata, cấu trúc, thuộc tính mô hình có hiệu lực nào | Load request mới đã được hợp nhất |
| Request đã nạp xong | Request nào, phạm vi nào, số dòng được nhận/từ chối nào | Standard aDSO đã có trạng thái báo cáo mới |
| Request dữ liệu đã kích hoạt | Activation request, các load request thuộc nó, kết quả và điểm cắt | Mọi đích phía sau đã nhận delta |
| Query đã chạy được | Nguồn, người xem, bộ lọc, thời điểm và tập chứng từ | Dữ liệu đủ và đúng theo câu hỏi nghiệp vụ |

Tài liệu SAP phân biệt các bảng lõi, việc sử dụng chúng theo modeling properties và các giao diện đọc tương ứng. Bài này chỉ dùng tên bảng theo vai trò để giải thích bằng chứng. Không viết truy vấn trực tiếp vào các bảng vật lý để kiểm tra, sửa dữ liệu hoặc bỏ qua giao diện được hỗ trợ. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

Trong hồ sơ học tập, nên ghi riêng ba nhãn: **metadata đã xác minh**, **load đã đối chiếu**, **activation đã đối chiếu**. Không sao chép một trạng thái “thành công” vào cả ba ô.

### 1.2. Tên aDSO chưa đủ để chọn hành động

Không đoán hành vi từ tiền tố kỹ thuật, tên chương hoặc việc một aDSO khác từng cần activation. Người rà soát cần bằng chứng về loại aDSO và các thuộc tính có hiệu lực ở đúng môi trường, đúng phiên bản.

| Cấu hình được mô tả trong tài liệu | Ý nghĩa cần phân biệt | Cách đọc kết quả trong bài |
|---|---|---|
| Standard dùng activation | Hợp nhất theo semantic key và hành vi cập nhật | Load xong và active mới là hai mốc khác nhau |
| Standard với Write Change Log | Có thêm bằng chứng thay đổi cho luồng delta phù hợp | Kiểm cả current state lẫn thay đổi cần bàn giao |
| Staging, Inbound Queue Only | Giữ các phiên bản ở inbound theo request | Không tự thêm bước activation để “cho giống Standard” |
| Data Mart | Activation có nghĩa compression | Không hiểu là lần đầu làm dữ liệu có thể nhìn thấy |
| Direct Update hoặc biến thể khác | Đường ghi và khả năng quản lý khác | Ngoài oracle; cần hồ sơ riêng trước khi kết luận |

SAP mô tả Staging với **Inbound Queue Only** là cách giữ các lần nhận trong inbound bằng khóa kỹ thuật. Đây không phải lời bảo đảm rằng mọi biến thể Staging đều có hành vi giống nhau. [SAP Learning: Using the Staging DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-staging-datastore-object_a30e2276-93ca-4082-9650-28b11d3140df)

Trong bài thực hành chính, cấu hình đã chốt là **Standard, cần activation, dùng Write Change Log, amount theo nghĩa ảnh sau/overwrite**. Không dùng Unique Data Records; các khóa đã có sẽ được sửa hoặc xóa theo hợp đồng giả lập. Việc bài có kiểm tính duy nhất của một request không có nghĩa đã chọn tùy chọn SAP cùng tên.

## 2. Ba mốc dữ liệu phải đối chiếu riêng

### 2.1. Standard aDSO: inbound không phải trạng thái báo cáo đã hợp nhất

Theo mô tả Standard aDSO trong khóa học SAP, dữ liệu được nạp vào inbound; activation xử lý để cập nhật active data và, trong mô hình dùng change log, lưu thay đổi. Báo cáo của Standard trong tình huống này đọc active data. Key figure có thể có các cách cập nhật khác nhau, vì vậy phải xác minh lựa chọn thực tế thay vì mặc định mọi giá trị đều cộng. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Ta đặt ba mốc có tên riêng:

1. **C0:** trạng thái đã được chốt trước các request mới.
2. **Loaded:** các thay đổi đã nằm trong vùng nhận giả lập, nhưng current state của bài vẫn ở C0.
3. **C1/C2:** sau khi xử lý lần lượt L1/L2, có snapshot mới và tập đóng góp thay đổi tương ứng.

Một load request có bốn dòng không bắt buộc tạo bốn dòng mới trong active data. Bốn dòng đó có thể sửa hai khóa, xóa một khóa và thêm một khóa. Số dòng active cuối phụ thuộc ngữ nghĩa, không chỉ phụ thuộc số dòng nhận.

### 2.2. Activation cũng không có nghĩa đích phía sau đã xong

Nếu mô hình cần đưa delta sang tầng sau, cần thêm một mốc: đích đã nhận những thay đổi nào, thuộc activation request nào và đã đối chiếu ra sao. **Change log đã có** và **đích đã tiêu thụ đầy đủ** là hai bằng chứng khác nhau.

Một hồ sơ có thể ghi “C1 đã khớp trong aDSO; đích báo cáo phía sau chưa xác minh”. Cách ghi ấy hữu ích hơn kết luận toàn luồng đã xong khi mới thấy một công đoạn hoàn tất.

Trong thực tế cần giữ liên hệ giữa load request và activation/change-log request. SAP mô tả có thể xử lý nhiều load request trong một lần activation hoặc theo từng request; các ID mang vai trò khác nhau. Bài chọn L1→A1 và L2→A2 để dễ tính, không giả định mọi hệ thống đều có ánh xạ một–một. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

### 2.3. Data Mart: không dùng phép suy luận của Standard

Với Data Mart aDSO, SAP mô tả dữ liệu inbound và active cùng tham gia reporting; activation thực hiện compression, change log không được dùng theo cách của Standard. Vì vậy, “chưa activate nên chắc chưa nhìn thấy dữ liệu” là kết luận sai nếu áp chung cho Data Mart. [SAP Learning: Using the Data Mart DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-data-mart-datastore-object_d21a87ca-4002-418e-a69b-acb3148565d1)

Trong phần so sánh của bài, chỉ cần đọc ý nghĩa ấy. Không đổi một Data Mart thành Standard, không bật thuộc tính, không chạy compression và không thử loại bỏ zero để làm số dòng giống một bảng kiểm.

### 2.4. Sơ đồ cổng bằng chứng cho quyết định

```mermaid
flowchart TD
    CFG["Hồ sơ cấu hình và release"] --> TYPE{"Đúng biến thể aDSO?"}
    TYPE -->|"Standard của A005"| BASE["Chốt C0 và K cùng payload"]
    TYPE -->|"Data Mart hoặc biến thể khác"| OTHER["Đánh giá hợp đồng riêng, không áp oracle"]
    BASE --> LOAD["Đối chiếu L1 và L2 đã nhận"]
    LOAD --> READY{"Đủ scope, event và thứ tự?"}
    READY -->|"Không"| HOLD["HOLD và ghi bằng chứng còn thiếu"]
    READY -->|"Có trong fixture"| A1["Tính A1: C0 sang C1"]
    A1 --> A2["Tính A2: C1 sang C2"]
    A2 --> KEYS["So từng K, payload và nhóm"]
    KEYS --> LOG["So manifest và load-activation lineage"]
    LOG --> MATCH{"Tất cả khớp expected độc lập?"}
    MATCH -->|"Không"| FAIL["FAIL phạm vi mô hình, giữ chứng cứ"]
    MATCH -->|"Có"| PASS["PASS fixture, đích và runtime còn chưa kiểm"]
```

Các nút A1/A2 chỉ diễn tả phép tính trong bộ nhớ, không phải lệnh kích hoạt hệ thống. Hai cổng giữ riêng câu hỏi input đủ và output đúng: expected cuối khớp không tự thay thế bằng chứng nguồn đầy đủ. Nhánh khác cấu hình cần hợp đồng khác, không lách qua cổng bằng cách đổi nhãn Standard trong hồ sơ.

## 3. Hợp đồng cần có trước một quyết định activation

Một hồ sơ quyết định nên trả lời được các câu hỏi sau bằng artifact đã được phép dùng:

| Nhóm | Trường cần ghi | Ví dụ tổng hợp của bài |
|---|---|---|
| Danh tính | Sản phẩm/release, đối tượng, revision cấu hình | LAB_BW, cấu hình CFG-A005-v1 |
| Phạm vi | Nguồn, client, năm, công ty, bộ lọc | LAB_S4; client 100; năm 2026; company 1000/2000 |
| Grain | Một dòng active biểu diễn gì | Hiện trạng một dòng chứng từ tại nguồn đã chốt |
| Khóa | Namespace và thành phần nghiệp vụ | source/client/company/year/doc/item |
| Payload | Trường cần so bên cạnh amount | currency, department và amountMinor |
| Ngữ nghĩa | Ảnh sau hay số tăng thêm; xóa thế nào | AFTER thay payload, DELETE bằng khóa |
| Thứ tự | Quan hệ baseline và request | L1: C0→C1; L2: C1→C2 |
| Tính đầy đủ | Expected count, dấu complete và nội dung kiểm chứng | Mỗi request có 4 event được kê riêng |
| Đối chiếu | Expected snapshot và đóng góp độc lập | Bảng C0/C1/C2 và bảng contribution |
| Giới hạn | Điều chưa kiểm chứng | Runtime SAP, quyền thật, độ bền, tải đồng thời |

Các mã LAB, L1, A1, C1 là nhãn bài tập, không phải tên kỹ thuật được lấy từ SAP. Không biến một dấu complete do phía gửi tự ghi thành bằng chứng nguồn hoàn chỉnh. Trong bài nó là một điều kiện đầu vào phải có **cùng** danh sách expected và phép kiểm từng event. Trong dự án, bằng chứng hoàn chỉnh phải phù hợp cơ chế trích xuất, scope và quyền đã được phê duyệt.

### 3.1. Thứ tự có thể làm thay đổi kết quả

Ảnh sau thay thế giá trị cũ. Nếu A đổi từ 10000 lên 12000 rồi xuống 11000, trạng thái cuối là 11000, không phải 12000. Thời điểm request tới nơi không tự chứng minh thứ tự nghiệp vụ. Phải dựa vào hợp đồng nguồn và thứ tự được bảo đảm cho cùng khóa.

SAP nhấn mạnh sự phù hợp giữa dạng ảnh delta, MOVE/overwrite hoặc SUM và serialization. Không gán một quy tắc record mode chung cho mọi DataSource. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Oracle chỉ cho phép request số thứ tự kế tiếp. Đây là cách đặt rào kiểm tra của bài, không phải mô phỏng hàng đợi hay cơ chế serialization của SAP.

### 3.2. Scope và khả năng phục hồi không phải thao tác phụ

Khi có Snapshot Support, chỉ một FULL hoàn chỉnh với phạm vi nhất quán mới cho phép diễn giải dòng không còn xuất hiện như một thay đổi cần xử lý. Thiếu phân vùng hoặc đổi bộ lọc không chứng minh nghiệp vụ đã xóa dòng. [SAP Learning: Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97)

Bài chính **không dùng Snapshot Support**. L1 và L2 là các tập thay đổi có DELETE tường minh, không phải toàn bộ FULL. Do đó, E vắng mặt trong cả hai request vẫn phải còn trong current state.

Về phục hồi, giữ rõ phạm vi **Standard có Write Change Log**, thứ tự request và quan hệ đích phía sau. Không nói rollback một request đã activated là thao tác độc lập hoặc luôn sẵn có. Với Data Mart sau compression, thông tin request kỹ thuật đã bị gộp nên không áp lời hứa “xóa riêng request như cũ”. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Bài không thực hiện phục hồi. Khi bằng chứng trạng thái cuối chưa rõ, quyết định hợp lý là giữ kết quả ở trạng thái chờ xác minh thay vì tự nạp, xóa hoặc activate lại.

## 4. Fixture A005: chứng từ, request và điểm cắt

### 4.1. Miền dữ liệu của bài

Mọi dòng có source=LAB_S4, client="100", year="2026", item="001". Khóa K gồm sáu trường source/client/company/year/doc/item; ký hiệu A–G chỉ giúp đọc bảng, không thay thế K.

Các mã luôn là chuỗi. Company 1000/documentA và company 2000/documentA nếu cùng xuất hiện phải là hai khóa khác nhau. Department không thuộc K trong hợp đồng này; khi department thay đổi, khoản tiền chuyển nhóm nhưng vẫn là cùng dòng chứng từ.

amountMinor dùng số nguyên an toàn trong JavaScript:

- VND: một đơn vị bằng một đồng trong fixture.
- USD: một đơn vị bằng một cent trong fixture.
- Không có tổng chéo tiền tệ, quy đổi tỷ giá hoặc làm tròn.
- Quy ước minor của bài không xác nhận kiểu vật lý hay scale của cột SAP thật.

### 4.2. Baseline C0 độc lập

| ref | company | doc | department | currency | amountMinor |
|---|---|---|---|---|---:|
| A | 1000 | A | D1 | VND | 10000 |
| B | 1000 | B | D1 | VND | -2000 |
| C | 1000 | C | D2 | VND | 0 |
| D | 1000 | D | D4 | USD | 5000 |
| E | 2000 | E | D3 | VND | 3000 |

C0 có 5 dòng. VND=10000−2000+0+3000=11000; USD=5000 cent, tức 50,00 USD. B là dòng âm hợp lệ. C là dòng zero hợp lệ. Không được bỏ hai dòng này chỉ vì chúng làm bảng khó nhìn.

### 4.3. Hai load request tổng hợp

Mỗi request có đủ 4 event. L1 có previousCut=0, seq=1; L2 có previousCut=1, seq=2. Cả hai dùng cùng scope, CFG-A005-v1 và cờ complete=true. Không gán nghĩa FULL cho cờ complete: nó chỉ nói tập thay đổi được kê của request đã đủ theo hợp đồng bài.

| Request | event | mode | ref/company | department mới | currency mới | amountMinor mới | Ý nghĩa |
|---|---|---|---|---|---|---:|---|
| L1 | e1 | AFTER | A/1000 | D1 | VND | 12000 | Thay hiện trạng A |
| L1 | e2 | DELETE | B/1000 | Không có | Không có | Không có | Xóa dòng B đang âm |
| L1 | e3 | AFTER | F/1000 | D2 | VND | 4000 | Thêm khóa F |
| L1 | e4 | AFTER | D/1000 | D4 | USD | 6500 | Thay hiện trạng D |
| L2 | e5 | AFTER | A/1000 | D2 | VND | 11000 | Đổi tiền và đổi nhóm A |
| L2 | e6 | AFTER | F/1000 | D2 | VND | 4000 | Payload không đổi |
| L2 | e7 | AFTER | G/2000 | D3 | VND | -1000 | Thêm dòng âm G |
| L2 | e8 | DELETE | C/1000 | Không có | Không có | Không có | Xóa dòng zero C |

DELETE chỉ mang đủ K, không có currency, amountMinor hoặc department. Dùng AFTER với amount=0 thay DELETE sẽ giữ một dòng zero, khác tập khóa mong đợi.

Request L2 nhắc lại F với cùng payload nhưng không phải replay L1. Nó có event mới, thuộc mốc mới. Trong oracle, e6 được kiểm và xử lý như no-op về payload, không sinh contribution. Không suy ra từ đó rằng mọi runtime SAP sẽ tạo đúng số dòng change log như oracle.

## 5. Tự tính current state trước khi đọc mã

### 5.1. Sau load, trước activation

Giả sử L1 và L2 đã được đưa vào inbound giả lập, chưa có activation nào:

| Đại lượng | Kết quả |
|---|---|
| Số load request trong inbound | 2 |
| Số event trong inbound | 8 |
| Current cut | C0 |
| Dòng trong current | 5 |
| Tiền trong current | VND 11000; USD 5000 minor |
| Đã có bằng chứng báo cáo SAP thực tế? | Chưa kiểm thử |

Không cộng current với tất cả ảnh trong inbound để gọi là trạng thái báo cáo của Standard. Ví dụ cộng 10000+12000+11000 tạo 33000, trong khi sau hai bước A chỉ còn 11000.

### 5.2. Sau A1: L1 được hợp nhất vào C0

| ref | company | department | currency | amountMinor |
|---|---|---|---|---:|
| A | 1000 | D1 | VND | 12000 |
| C | 1000 | D2 | VND | 0 |
| D | 1000 | D4 | USD | 6500 |
| E | 2000 | D3 | VND | 3000 |
| F | 1000 | D2 | VND | 4000 |

C1 vẫn 5 dòng: B biến mất, F được thêm. VND=12000+0+3000+4000=19000; USD=6500 minor. Xóa B=-2000 làm tổng VND **tăng 2000**, không giảm 2000.

Trong inbound chỉ còn L2 với 4 event. Có một activation receipt A1 tham chiếu L1. Đó là ba số đếm khác nhau: dòng hiện trạng 5, event chưa xử lý 4 và activation receipt 1.

### 5.3. Sau A2: L2 được hợp nhất vào C1

| ref | company | department | currency | amountMinor |
|---|---|---|---|---:|
| A | 1000 | D2 | VND | 11000 |
| D | 1000 | D4 | USD | 6500 |
| E | 2000 | D3 | VND | 3000 |
| F | 1000 | D2 | VND | 4000 |
| G | 2000 | D3 | VND | -1000 |

C2 có 5 dòng. VND=11000+3000+4000−1000=17000; USD=6500 minor. C đã xóa dù việc xóa nó không làm đổi tổng tiền. E vẫn còn dù không có trong L1/L2.

| Cut | Dòng current | VND minor | USD minor | Request chưa activation |
|---|---:|---:|---:|---:|
| C0 sau khi load L1/L2 | 5 | 11000 | 5000 | 2 |
| C1 sau A1 | 5 | 19000 | 6500 | 1 |
| C2 sau A2 | 5 | 17000 | 6500 | 0 |

Số dòng 5 được giữ ở cả ba cut không chứng minh tập chứng từ không đổi. Mỗi cut phải so đủ K và payload.

## 6. Tính thay đổi theo nhóm để không che một lần chuyển department

### 6.1. Signed contribution là công cụ đối chiếu của bài

Oracle dùng manifest đóng góp có dấu để kiểm rằng thay đổi current có thể giải thích theo nhóm. Đây là **biểu diễn logic riêng**, không phải bản sao vật lý change log, không gán mã record mode SAP hoặc số dòng bắt buộc cho SAP.

Quy tắc của fixture:

- AFTER mới: thêm contribution của payload mới.
- AFTER sửa payload: đảo contribution cũ rồi thêm contribution mới.
- AFTER giống hệt payload: không thêm contribution.
- DELETE: đảo contribution cũ, kể cả giá trị 0.
- Đóng góp giữ K, event, request, department và currency.
- Xóa một dòng âm tạo contribution dương.
- Chuyển nhóm cần đảo ở nhóm cũ và cộng ở nhóm mới.

| Request/event | side | ref | department | currency | signedMinor |
|---|---|---|---|---|---:|
| L1/e1 | OLD | A | D1 | VND | -10000 |
| L1/e1 | NEW | A | D1 | VND | 12000 |
| L1/e2 | OLD | B | D1 | VND | 2000 |
| L1/e3 | NEW | F | D2 | VND | 4000 |
| L1/e4 | OLD | D | D4 | USD | -5000 |
| L1/e4 | NEW | D | D4 | USD | 6500 |
| L2/e5 | OLD | A | D1 | VND | -12000 |
| L2/e5 | NEW | A | D2 | VND | 11000 |
| L2/e7 | NEW | G | D3 | VND | -1000 |
| L2/e8 | OLD | C | D2 | VND | 0 |

Bảng có **10 contribution**, không phải 8 event hoặc 5 dòng current. L1 có 6 contribution, L2 có 4. e6 không có contribution vì payload không đổi. e8 có contribution 0 vì xóa một danh tính có thật.

### 6.2. Đối chiếu nhóm C0→C2

| company/department/currency | C0 count/sum | C1 count/sum | C2 count/sum |
|---|---|---|---|
| 1000/D1/VND | 2/8000 | 1/12000 | Không có |
| 1000/D2/VND | 1/0 | 2/4000 | 2/15000 |
| 1000/D4/USD | 1/5000 | 1/6500 | 1/6500 |
| 2000/D3/VND | 1/3000 | 1/3000 | 2/2000 |

Không có nhóm 1000/D1/VND ở C2 khác với có một nhóm mang tổng 0. Bài giữ cả tập nhóm và count để phân biệt.

A chuyển D1→D2 ở e5: tổng VND chỉ giảm 1000, nhưng nhóm D1 giảm 12000 và D2 tăng 11000. Một phép kiểm chỉ xét chênh lệch tổng sẽ bỏ sót việc gắn nhầm department mới.

### 6.3. Đường kiểm từ log về current

Với từng nhóm, kiểm:

**Số tiền ở cut trước + tổng signed contribution của đoạn = số tiền ở cut sau.**

Đẳng thức này cần cho tiền nhưng chưa đủ cho danh tính. Xóa C có contribution 0 nên vẫn phải kiểm tập K và receipt e8. Tương tự, hai contribution sai bù trừ có thể giữ tổng theo currency; phải so từng contribution với manifest độc lập.

## 7. Oracle JavaScript hoàn toàn trong bộ nhớ

Mã dưới đây dùng literal input và literal expected được viết riêng. Không đọc file, không mở socket, không gọi API và không chứa lệnh SAP. Không dùng mã này như thư viện quản lý request thật.

Contribution của dòng zero được chuẩn hóa về số 0, tránh phân biệt kỹ thuật -0 và 0 của JavaScript trong phép so sánh nghiêm ngặt; danh tính contribution vẫn được giữ. Các hàm load/activate chỉ là mô hình giáo khoa. Chúng giữ bản sao state, nên một lỗi sẽ không làm thay đổi state đầu vào. Tính chất ấy không chứng minh cơ chế transaction hoặc khả năng phục hồi của SAP.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const ok = (v, m) => { assert.ok(v, m); checks++; };
const eq = (a, b, m) => { assert.deepEqual(a, b, m); checks++; };
const clone = x => structuredClone(x);
const SCOPE = "LAB_S4|100|2026|1000,2000";
const CONFIG = "CFG-A005-v1";
const fields = ["source","client","company","year","doc","item"];
const fail = (v, code) => { if (!v) throw Error(code); };
const str = v => typeof v === "string" && v.length > 0;
const key = r => JSON.stringify(fields.map(f => r[f]));
const sig = x => JSON.stringify(x);
const row = (doc, company, department, currency, amountMinor) => ({
  source:"LAB_S4", client:"100", company, year:"2026",
  doc, item:"001", department, currency, amountMinor
});
const baseline = [
  row("A","1000","D1","VND",10000),
  row("B","1000","D1","VND",-2000),
  row("C","1000","D2","VND",0),
  row("D","1000","D4","USD",5000),
  row("E","2000","D3","VND",3000)
];
const after = (id, r) => ({id, mode:"AFTER", ...r});
const del = (id, doc, company) => ({
  id, mode:"DELETE", source:"LAB_S4", client:"100",
  company, year:"2026", doc, item:"001"
});
const req = (id, seq, events) => ({
  id, seq, previousCut:seq-1, scope:SCOPE, config:CONFIG,
  complete:true, expectedCount:4, events
});
const L1 = req("L1",1,[
  after("e1",row("A","1000","D1","VND",12000)),
  del("e2","B","1000"),
  after("e3",row("F","1000","D2","VND",4000)),
  after("e4",row("D","1000","D4","USD",6500))
]);
const L2 = req("L2",2,[
  after("e5",row("A","1000","D2","VND",11000)),
  after("e6",row("F","1000","D2","VND",4000)),
  after("e7",row("G","2000","D3","VND",-1000)),
  del("e8","C","1000")
]);
function validateRow(r) {
  fail(fields.every(f => str(r[f])), "KEY_TYPE");
  fail(r.source === "LAB_S4" && r.client === "100"
    && r.year === "2026"
    && ["1000","2000"].includes(r.company), "ROW_SCOPE");
  fail(str(r.department), "DEPARTMENT");
  fail(typeof r.currency === "string"
    && ["VND","USD"].includes(r.currency), "CURRENCY");
  fail(Number.isSafeInteger(r.amountMinor), "AMOUNT");
}
function validateRequest(r) {
  fail(r && typeof r === "object" && !Array.isArray(r), "REQUEST");
  fail(str(r.id) && Number.isSafeInteger(r.seq)
    && r.seq > 0 && r.previousCut === r.seq-1, "REQUEST_ID");
  fail(r.scope === SCOPE && r.config === CONFIG, "SCOPE_CONFIG");
  fail(r.complete === true, "INCOMPLETE");
  fail(Number.isSafeInteger(r.expectedCount)
    && r.expectedCount > 0 && Array.isArray(r.events)
    && r.events.length === r.expectedCount, "COUNT");
  const ids = new Set(), keys = new Set();
  for (const e of r.events) {
    fail(e && typeof e === "object" && !Array.isArray(e), "EVENT");
    fail(str(e.id) && !ids.has(e.id), "EVENT_ID");
    ids.add(e.id);
    fail(fields.every(f => str(e[f])), "KEY_TYPE");
    fail(e.source === "LAB_S4" && e.client === "100"
      && e.year === "2026"
      && ["1000","2000"].includes(e.company), "ROW_SCOPE");
    fail(!keys.has(key(e)), "DUPLICATE_KEY_IN_REQUEST");
    keys.add(key(e));
    fail(["AFTER","DELETE"].includes(e.mode), "MODE");
    if (e.mode === "AFTER") validateRow(e);
    else fail(!["department","currency","amountMinor"]
      .some(f => Object.hasOwn(e,f)), "DELETE_SHAPE");
  }
}
function start() {
  baseline.forEach(validateRow);
  fail(new Set(baseline.map(key)).size === baseline.length, "BASELINE_KEY");
  return {cut:0, active:clone(baseline), inbound:[],
    receipts:[], log:[], loaded:[]};
}
function load(state, request) {
  validateRequest(request);
  const s = clone(state), fingerprint = sig(request);
  const previous = s.loaded.find(x => x.id === request.id);
  if (previous) {
    fail(previous.fingerprint === fingerprint, "REQUEST_CONFLICT");
    return {state:s, outcome:"DUPLICATE_LOAD"};
  }
  fail(!s.loaded.some(x => x.seq === request.seq), "SEQUENCE_CONFLICT");
  const priorEvents = new Set(s.loaded.flatMap(x => x.eventIds));
  fail(request.events.every(e => !priorEvents.has(e.id)), "EVENT_REUSED");
  s.inbound.push(clone(request));
  s.loaded.push({id:request.id, seq:request.seq, fingerprint,
    eventIds:request.events.map(e => e.id)});
  return {state:s, outcome:"LOADED"};
}
function payload(e) {
  const r = Object.fromEntries(fields.map(f => [f,e[f]]));
  return {...r, department:e.department, currency:e.currency,
    amountMinor:e.amountMinor};
}
function activate(state, requestId) {
  const s = clone(state);
  if (s.receipts.some(x => x.load === requestId))
    return {state:s, outcome:"ALREADY_ACTIVATED"};
  const r = s.inbound.find(x => x.id === requestId);
  fail(r, "NOT_LOADED");
  validateRequest(r);
  fail(r.seq === s.cut+1 && r.previousCut === s.cut, "ORDER");
  const rows = new Map(s.active.map(x => [key(x),x]));
  const add = (e, side, v, sign) => s.log.push({
    load:r.id, event:e.id, side, key:key(v),
    company:v.company, department:v.department,
    currency:v.currency, signedMinor:v.amountMinor === 0 ? 0 : sign*v.amountMinor
  });
  for (const e of r.events) {
    const k = key(e), old = rows.get(k);
    if (e.mode === "DELETE") {
      fail(old, "DELETE_ABSENT");
      add(e,"OLD",old,-1);
      rows.delete(k);
    } else {
      const next = payload(e);
      if (old && sig(old) === sig(next)) continue;
      if (old) add(e,"OLD",old,-1);
      add(e,"NEW",next,1);
      rows.set(k,next);
    }
  }
  s.active = [...rows.values()];
  s.inbound = s.inbound.filter(x => x.id !== r.id);
  s.cut = r.seq;
  s.receipts.push({activation:"A"+r.seq, load:r.id,
    cut:r.seq, eventCount:r.events.length});
  return {state:s, outcome:"ACTIVATED"};
}
const canonical = rows => rows.map(x => [key(x),x])
  .sort((a,b) => a[0].localeCompare(b[0]));
function totals(rows, amountField="amountMinor") {
  const t = {};
  for (const r of rows) t[r.currency]=(t[r.currency]||0)+r[amountField];
  return t;
}
function groups(rows) {
  const t = {};
  for (const r of rows) {
    const k = JSON.stringify([r.company,r.department,r.currency]);
    t[k] ||= {count:0,sum:0};
    t[k].count++; t[k].sum += r.amountMinor;
  }
  return t;
}
function rejection(fn, input, code) {
  const before = sig(input);
  assert.throws(() => fn(input), e => e.message === code);
  checks++;
  eq(sig(input), before, code+"_NO_MUTATION");
}
const expected1 = [
  row("A","1000","D1","VND",12000),
  row("C","1000","D2","VND",0),
  row("D","1000","D4","USD",6500),
  row("E","2000","D3","VND",3000),
  row("F","1000","D2","VND",4000)
];
const expected2 = [
  row("A","1000","D2","VND",11000),
  row("D","1000","D4","USD",6500),
  row("E","2000","D3","VND",3000),
  row("F","1000","D2","VND",4000),
  row("G","2000","D3","VND",-1000)
];
// Literal signed manifest; not generated by activate().
const expectedLog = [
  ["L1","e1","OLD","A","1000","D1","VND",-10000],
  ["L1","e1","NEW","A","1000","D1","VND",12000],
  ["L1","e2","OLD","B","1000","D1","VND",2000],
  ["L1","e3","NEW","F","1000","D2","VND",4000],
  ["L1","e4","OLD","D","1000","D4","USD",-5000],
  ["L1","e4","NEW","D","1000","D4","USD",6500],
  ["L2","e5","OLD","A","1000","D1","VND",-12000],
  ["L2","e5","NEW","A","1000","D2","VND",11000],
  ["L2","e7","NEW","G","2000","D3","VND",-1000],
  ["L2","e8","OLD","C","1000","D2","VND",0]
].map(([load,event,side,doc,company,department,currency,signedMinor]) => ({
  load,event,side,
  key:JSON.stringify(["LAB_S4","100",company,"2026",doc,"001"]),
  company,department,currency,signedMinor
}));
const s0 = start(), baseFingerprint = sig(s0);
eq(totals(s0.active),{VND:11000,USD:5000},"C0_TOTALS");
let s = load(s0,L1).state;
s = load(s,L2).state;
eq(canonical(s.active),canonical(baseline),"LOAD_DOES_NOT_ACTIVATE");
eq(s.inbound.map(x=>x.events.length),[4,4],"INBOUND_8");
const duplicate = load(s,L1);
eq(duplicate.outcome,"DUPLICATE_LOAD","LOAD_REPLAY");
eq(duplicate.state,s,"LOAD_REPLAY_NO_CHANGE");
rejection(x=>activate(x,"L2"),s,"ORDER");
const c1 = activate(s,"L1").state;
eq(canonical(c1.active),canonical(expected1),"C1_FULL_PAYLOAD");
eq(totals(c1.active),{VND:19000,USD:6500},"C1_TOTALS");
eq(c1.inbound.map(x=>x.id),["L2"],"C1_INBOUND");
eq(c1.log.length,6,"C1_LOG");
const c2 = activate(c1,"L2").state;
eq(canonical(c2.active),canonical(expected2),"C2_FULL_PAYLOAD");
eq(totals(c2.active),{VND:17000,USD:6500},"C2_TOTALS");
eq(c2.inbound,[],"C2_INBOUND");
eq(c2.log,expectedLog,"EACH_SIGNED_CONTRIBUTION");
eq(c2.receipts,[
  {activation:"A1",load:"L1",cut:1,eventCount:4},
  {activation:"A2",load:"L2",cut:2,eventCount:4}
],"LOAD_ACTIVATION_LINEAGE");
eq(groups(c2.active),{
  '["1000","D2","VND"]':{count:2,sum:15000},
  '["1000","D4","USD"]':{count:1,sum:6500},
  '["2000","D3","VND"]':{count:2,sum:2000}
},"C2_GROUPS");
const delta = totals(c2.log,"signedMinor");
eq(delta,{VND:6000,USD:1500},"LOG_DELTA");
eq({VND:11000+delta.VND,USD:5000+delta.USD},
  totals(c2.active),"BRIDGE_TOTALS");
const again = activate(c2,"L2");
eq(again.outcome,"ALREADY_ACTIVATED","ACTIVATION_REPLAY");
eq(again.state,c2,"ACTIVATION_REPLAY_NO_CHANGE");
rejection(x=>activate(x,"L9"),c2,"NOT_LOADED");
const badComplete = clone(L1); badComplete.complete=false;
rejection(x=>load(s0,x),badComplete,"INCOMPLETE");
const badCount = clone(L1); badCount.events.pop();
rejection(x=>load(s0,x),badCount,"COUNT");
const badScope = clone(L1); badScope.scope="OTHER";
rejection(x=>load(s0,x),badScope,"SCOPE_CONFIG");
const badKey = clone(L1); badKey.events[0].item=1;
rejection(x=>load(s0,x),badKey,"KEY_TYPE");
const badCurrency = clone(L1); badCurrency.events[0].currency=["VND"];
rejection(x=>load(s0,x),badCurrency,"CURRENCY");
const badAmount = clone(L1); badAmount.events[0].amountMinor="12000";
rejection(x=>load(s0,x),badAmount,"AMOUNT");
const badDelete = clone(L1); badDelete.events[1].amountMinor=0;
rejection(x=>load(s0,x),badDelete,"DELETE_SHAPE");
const repeatedKey = clone(L1);
repeatedKey.events[3]=after("e4",row("A","1000","D1","VND",13000));
rejection(x=>load(s0,x),repeatedKey,"DUPLICATE_KEY_IN_REQUEST");
const conflict = clone(L1); conflict.events[0].amountMinor=12001;
rejection(x=>load(s,x),conflict,"REQUEST_CONFLICT");
const absent = clone(L1); absent.events[1].doc="NOT_THERE";
const stagedAbsent = load(s0,absent).state;
rejection(x=>activate(x,"L1"),stagedAbsent,"DELETE_ABSENT");
const offset = clone(c2.active);
offset.find(x=>x.doc==="A").amountMinor-=100;
offset.find(x=>x.doc==="F").amountMinor+=100;
eq(totals(offset),totals(c2.active),"OFFSET_TOTALS_MATCH");
ok(sig(canonical(offset))!==sig(canonical(expected2)),"OFFSET_PAYLOAD_FAILS");
const wrongGroup = clone(c2.active);
wrongGroup.find(x=>x.doc==="A").department="D1";
eq(totals(wrongGroup),totals(c2.active),"GROUP_ERROR_TOTALS_MATCH");
ok(sig(groups(wrongGroup))!==sig(groups(expected2)),"GROUP_ERROR_DETECTED");
const missingZero = c1.active.filter(x=>x.doc!=="C");
eq(totals(missingZero),totals(c1.active),"ZERO_OMISSION_TOTALS_MATCH");
ok(canonical(missingZero).length!==canonical(expected1).length,"ZERO_KEY_MISSING");
const wrongLog = clone(c2.log);
wrongLog[0].signedMinor-=100;
wrongLog[1].signedMinor+=100;
eq(totals(wrongLog,"signedMinor"),delta,"LOG_OFFSET_TOTALS_MATCH");
ok(sig(wrongLog)!==sig(expectedLog),"LOG_OFFSET_MANIFEST_FAILS");
eq(sig(s0),baseFingerprint,"BASELINE_UNCHANGED");
console.log(JSON.stringify({
  checks, currentRows:c2.active.length, cuts:[s0.cut,c1.cut,c2.cut],
  events:8, contributions:c2.log.length,
  totals:totals(c2.active), activationReceipts:c2.receipts.length
},null,2));
```

### 7.1. Đọc đúng những gì oracle chứng minh

Chạy mã trong một môi trường Node.js phù hợp chỉ kiểm được các hàm thuần và fixture này. Không cần cài gói ngoài. Mã tự chạy assert và in số kiểm tra đã thực hiện; nếu một assert thất bại, không coi phần JSON ở một lần chạy cũ là kết quả của bản mã hiện tại.

Các lớp kiểm tra chính:

| Lớp | Bằng chứng trong mã | Sai lầm vẫn phải tránh |
|---|---|---|
| Load khác activation | Active không đổi sau load L1/L2 | Gán kết quả này cho Data Mart |
| Đúng thứ tự | L2 trước L1 bị ORDER | Coi seq của bài là protocol SAP |
| Current đúng | So literal expected1/expected2 theo toàn K và payload | Chỉ dùng count hoặc tổng |
| Delta giải thích được | So từng contribution và bridge theo currency | Coi số contribution là số change-log vật lý |
| Không mất danh tính zero | C1 bỏ C giữ tổng nhưng sai số dòng | Dùng zero elimination thay cho tiêu chí đầy đủ |
| Sai bù trừ vẫn bị bắt | Hai amount hoặc contribution đổi ngược dấu | Kết luận đúng chỉ vì SUM khớp |
| Replay an toàn trong hàm | Cùng request/activation không đổi state | Tự khẳng định SAP tự dedup mọi tải lại |
| Lỗi không sửa đầu vào | Fingerprint trước/sau từng ca âm | Khẳng định SAP transaction đã được thử |

Tính đầy đủ của source, metadata, quyền, concurrent load, khóa SAP, hiệu năng, thứ tự thực, xử lý lỗi thật và khả năng phục hồi đều chưa được thực thi. Bảng manifest có thể giúp thiết kế phép kiểm, không thay thế bằng chứng vận hành được cấp quyền.

### 7.2. Vì sao expected phải độc lập?

Nếu lấy output của activate() làm expected, một lỗi trong thuật toán có thể tự xác nhận chính nó. Bài viết riêng current snapshot và từng signed contribution bằng literal rồi mới so.

Tuy nhiên, độc lập ở mức viết literal không có nghĩa fixture bao phủ mọi lỗi có thể có. Ví dụ oracle chưa có ca kiểm đổi currency của một K; hợp đồng nguồn của bài không phát sự kiện ấy. Nếu yêu cầu thật có đổi currency, phải thêm hợp đồng và expected phù hợp, không lấy các assert hiện có làm bằng chứng đã hỗ trợ.

Fingerprint ở đây là chuỗi JSON của đúng input đã định; không phải chữ ký mật mã hoặc phép so chuẩn hóa mọi thứ tự thuộc tính. Hai request có cùng ý nghĩa nhưng biểu diễn khác cần hợp đồng riêng, không mặc định đi qua cơ chế replay của bài.

Mã chỉ chặn duplicate key **trong một request** theo giả định đơn giản hóa của fixture. Trong các DataSource thực, một khóa có thể có nhiều thay đổi hợp lệ trong cùng quá trình nạp; không chuyển ràng buộc bài thành quy tắc dọn trùng nguồn.

## 8. Từ màn hình request sang hồ sơ có thể kiểm tra

Trong một dự án đã được phê duyệt, người chịu trách nhiệm cần đọc trạng thái qua công cụ quản lý được hỗ trợ cho release đang dùng. Bài không chỉ dẫn thao tác hệ thống thật; các mục sau là yêu cầu đối với bằng chứng nhận từ môi trường kiểm thử đã được phép.

### 8.1. Bằng chứng trước activation

Hồ sơ trước xử lý cần có:

- Định danh aDSO và cấu hình có hiệu lực; không chỉ một ảnh chụp tên đối tượng.
- Các load request dự kiến nằm trong activation, cùng phạm vi và số dòng.
- Baseline active đã được chốt; các sai lệch cũ không bị che trong delta mới.
- Grain, K, payload và cách hiểu ảnh nguồn.
- Thứ tự hoặc mốc nguồn cần bảo toàn cho cùng khóa.
- Số dòng được nhận, bị từ chối và chưa rõ kết quả ở đúng công đoạn.
- Snapshot expected theo phạm vi và cut để đối chiếu.
- Điều kiện dừng nếu thiếu quyền, thiếu partition, thiếu mapping hoặc trạng thái không rõ.

Không yêu cầu thu thập mật khẩu, hostname hoặc trích toàn bộ dữ liệu cá nhân chỉ để hoàn thành hồ sơ. Dùng mã tham chiếu đến bằng chứng được cấp quyền khi đủ.

### 8.2. Bằng chứng sau activation

Một receipt hữu ích phải trả lời:

1. Activation nào liên quan những load request nào?
2. Các request đã chọn đều đã được xử lý hay còn phần chờ?
3. Cut nào hiện có trong active?
4. Tập K có missing, extra hoặc multiplicity sai không?
5. Mỗi payload có khớp expected không?
6. Count và amount theo nhóm/currency có khớp không?
7. Delta/đích phía sau đã kiểm đến đâu?
8. Phần nào chưa kiểm hoặc đang HOLD?

Từ C1 của bài, có thể viết: “L1→A1 khớp 5 dòng active; B không còn, F xuất hiện; VND 19000/USD 6500 minor; L2 còn chờ. Kết quả chỉ là mô hình bộ nhớ”. Không nên viết “đã chạy thành công toàn bộ dữ liệu tháng 12”, vì L2 chưa xử lý và không có bằng chứng SAP.

### 8.3. Trạng thái load, activation và nghiệp vụ cần ba ô riêng

| Load | Activation | Đối chiếu nghiệp vụ | Cách hiểu |
|---|---|---|---|
| Hoàn tất theo hồ sơ | Chưa có | Chưa so | Chưa đủ kết luận cut mới của Standard |
| Hoàn tất | Hoàn tất theo hồ sơ | Sai K hoặc payload | Không nghiệm thu số liệu |
| Chưa rõ đầy đủ | Có trạng thái thành công | Tổng khớp | HOLD vì chưa chứng minh input đủ |
| Hoàn tất | Hoàn tất | K/payload/nhóm khớp | Đạt phạm vi đã kiểm, chưa bao gồm điều chưa thử |
| Hoàn tất | C1 xong, L2 chờ | C1 khớp | Không tự tuyên bố đã đạt C2 |

Cột “hoàn tất” ở đây là nhãn hồ sơ tổng quát, không ánh xạ cố định vào màu hay chuỗi trạng thái SAP. Giao diện và chi tiết monitor phụ thuộc release; không bịa log kỹ thuật giống như được trích từ một tenant thật.

## 9. Các tình huống cần dừng kết luận

### 9.1. Load xong nhưng không thấy số mới

Trong Standard của fixture, active ở C0 khi L1/L2 mới loaded là bình thường. Nhưng trong hệ thống thật vẫn phải xác minh cấu hình, request, nguồn báo cáo, bộ lọc, cache và phạm vi quyền trước khi gán một nguyên nhân.

Đầu ra của bài chỉ là nhận định có điều kiện: **nếu đúng cấu hình và báo cáo đọc active ở cut cũ, cần bằng chứng activation tương ứng**. Nó không cho phép tự activate một request chưa được phê duyệt.

### 9.2. Activation được báo thành công nhưng tổng tiền sai

Bắt đầu từ hợp đồng: liệu nguồn gửi after image mà mapping lại cộng? Có mất currency reference không? Có thiếu company trong K hoặc sai department không? Đối chiếu đúng snapshot trước khi đổ lỗi cho runtime.

Dữ liệu A minh họa lỗi cộng ảnh: 10000+12000+11000=33000, cao hơn current 11000. Lỗi này thuộc ngữ nghĩa áp dụng ảnh, không thể chữa bằng việc chạy lại cùng phép cộng.

### 9.3. Tổng khớp nhưng người dùng báo thiếu chứng từ

C ở C1 có tiền 0. Nếu thiếu C, VND vẫn 19000 nhưng tập K sai. Ở C2, C phải vắng vì DELETE e8 đã được xử lý; cùng một hiện tượng “không thấy C” có kết luận khác nhau tùy cut.

Do đó câu hỏi “dòng này đáng lẽ còn không?” phải gắn snapshot, request và hợp đồng xóa. Đừng tự chèn dòng zero để làm count khớp khi cut thật đã thay đổi.

### 9.4. L2 đến trước L1 hoặc thứ tự chưa chứng minh

Oracle từ chối ORDER. Trong vận hành, không tự đảo các request chỉ theo giờ nhận, tên file hoặc số request nhìn lớn hơn. Giữ hồ sơ thiếu bằng chứng thứ tự và chỉ ra khóa nào có nhiều ảnh có thể bị ghi ngược.

Bài không mô phỏng activation song song, hàng đợi khóa, lỗi hạ tầng hoặc xử lý tiếp sau một lần thất bại. Không dùng tính chất clone trong mã để khẳng định môi trường thật an toàn khi thử lại.

### 9.5. Một lần activation gộp nhiều load request

Số activation receipt không nhất thiết bằng số load request. Nếu A12 gộp L1/L2, hồ sơ phải giữ membership đầy đủ và snapshot đích cùng cut. Người rà soát vẫn cần lý giải ảnh A và các thay đổi nhóm, dù phép tính nội bộ được gộp.

Oracle chọn hai activation riêng. Muốn kiểm kịch bản gộp, cần expected và quan hệ request mới; không đổi tên A1 thành A12 trong receipt rồi coi đã thử.

### 9.6. Thiếu partition nhưng được gọi là FULL

Ví dụ ngoài fixture: active có A=100/B=50. Lần nhận mới chỉ có A=120. Nếu hoàn chỉnh cùng scope và được xác minh, B vắng có thể thuộc tình huống Snapshot Support. Nếu partition của B chưa đến, 120 là tổng thiếu; khi B=50 được xác minh vẫn còn, current đúng là 170. Chỉ khác điều kiện đầy đủ mà ý nghĩa B đã thay đổi.

Đây là ca độc lập, không cộng vào C0/C1/C2. Không dùng DELETE ngầm cho một tập thay đổi như L1/L2. Không xóa nội dung aDSO để “làm sạch snapshot” trong phạm vi bài.

### 9.7. Có đề nghị rollback cho nhanh

Hồ sơ cần nêu request, trạng thái trước/sau, cấu hình Write Change Log và các đích phụ thuộc. Khả năng được mô tả trong tài liệu của Standard không phải chấp thuận thực hiện trên dữ liệu thật. Không đánh đồng rollback, selective deletion, xóa request chưa activation hoặc compression Data Mart.

Trong bài, kết quả xử lý sai là **không nghiệm thu và giữ bằng chứng**, không có hàm rollback. Một hành động sửa thật cần quy trình, quyền và phạm vi đã được xác định riêng.

## 10. Sản phẩm mẫu: hồ sơ quyết định activation A005-v1

### 10.1. Bối cảnh và đầu vào đã chốt

Nhóm học tập cần giải thích vì sao báo cáo Standard chưa có F sau khi L1/L2 đã load và cần biết bằng chứng nào đủ để kết luận C2. Đầu vào là C0, hai request cùng scope và bảng expected ở mục 4–6. Người rà soát chỉ nhận fixture tổng hợp, không có metadata hoặc log SAP thật. Chủ sở hữu giả lập của hồ sơ là Data Steward A005; vai trò này chịu trách nhiệm tính nhất quán của bản bàn giao, không đại diện chữ ký phê duyệt vận hành.

### 10.2. Hồ sơ bàn giao hoàn chỉnh

| Trường hồ sơ | Giá trị đã chốt | Cách kiểm lại |
|---|---|---|
| ID và phạm vi kết luận | A005-v1; PASS_LOGIC_FIXTURE | Chỉ áp dụng các literal của bài, không phải trạng thái tenant |
| Cấu hình logic | CFG-A005-v1; Standard cần activation, Write Change Log; AFTER overwrite | Đối chiếu hợp đồng mục 1 và 3; metadata SAP thật CHƯA XÁC MINH |
| Scope và danh tính | LAB_S4/client100/year2026/company1000,2000; K gồm sáu trường | So đầy đủ source/client/company/year/doc/item; không dùng ref A–G làm K |
| Điểm đầu | C0: {A,B,C,D,E}; 5 dòng, VND11000/USD5000 minor | Từng payload và nhóm ở baseline độc lập |
| Nhận dữ liệu | L1 có e1–e4, L2 có e5–e8; mỗi request đủ4 event | Sau load có2 request/8 event inbound; active vẫn C0 |
| Membership lần một | L1→A1, previousCut0/seq1, C1 | {A,C,D,E,F};5 dòng, VND19000/USD6500 minor; L2 còn chờ |
| Membership lần hai | L2→A2, previousCut1/seq2, C2 | {A,D,E,F,G};5 dòng, VND17000/USD6500 minor; inbound rỗng |
| Toàn dòng ở C2 | A1000/D2/VND11000; D1000/D4/USD6500; E2000/D3/VND3000; F1000/D2/VND4000; G2000/D3/VND−1000 | Các trường source/client/year/item giữ giá trị chung đã chốt; không mất hoặc thêm K |
| Nhóm C2 | 1000/D2/VND=2/15000;1000/D4/USD=1/6500;2000/D3/VND=2/2000 | Không có nhóm1000/D1/VND; count và sum cùng khớp |
| Manifest logic | L1 có6, L2 có4 contribution; tổng10 | So từng load/event/side/K/department/currency/signedMinor với mục6.1 |
| Biên đặc biệt | e2 loại số âm; e5 chuyển nhóm; e6 no-op; e8 xóa zero | e2 đóng góp+2000; e5−12000D1/+11000D2; e6 không contribution; e8 OLD C/0 |
| Replay và lỗi | DUPLICATE_LOAD hoặc ALREADY_ACTIVATED giữ state; conflict/order bị từ chối | Kiểm outcome và fingerprint, không chỉ số tiền |
| Giới hạn và quyết định | PASS logic; SAP runtime/quyền/hiệu năng/đích thật NOT_EXECUTED | Không có tải, activation, cấu hình, rollback hoặc phát hành thật |

Kết luận có thể giao: **A005-v1 giải thích được C0→C1→C2 và từng contribution trong mô hình; không có bằng chứng để xác nhận hệ SAP hoặc đích báo cáo thực đã ở C2.** Nếu người nhận cần nghiệm thu thật, hồ sơ còn chờ release/cấu hình, request membership, snapshot cùng cut, bằng chứng qua giao diện được hỗ trợ và quyền xem phù hợp. Không điền các ô còn thiếu bằng kết quả oracle.

### 10.3. Vì sao chọn cách thiết kế này?

1. **Tách membership và snapshot:** số lần activation không nói thay đổi nào đã vào. Giữ L1→A1/L2→A2 giúp người đọc chứng minh C1 còn L2 chờ thay vì nhận nhầm C2.
2. **K không chứa department:** e5 là thay thuộc tính của A, không phải chứng từ mới. Đảo nhóm cũ rồi thêm nhóm mới bảo toàn diễn giải báo cáo mà không nhân danh tính A.
3. **Expected toàn dòng viết độc lập:** current sai A−100/F+100 vẫn qua tổng D2. So payload theo K chặn một oracle chỉ tự khẳng định các tổng do chính nó tạo ra.
4. **Manifest giữ zero và no-op khác nhau:** e8 chứng minh việc loại danh tính C; e6 xác nhận một event đã xử lý dù không đổi tiền. Một bộ đếm contribution không thể thay bộ đếm event.
5. **Cổng runtime riêng:** PASS fixture trả lời tính nhất quán mô hình, không chứng minh quyền hoặc cấu hình release. Tách phần chờ tránh biến hồ sơ học tập thành chấp thuận thao tác thật.

### 10.4. Ngoại lệ và tiêu chí nghiệm thu

Nếu L2 được xét trước L1, kết quả là ORDER và state đầu vào phải giữ nguyên; ghi thiếu thứ tự, không tự sắp request theo tên. Nếu cùng ID L1 có payload khác, ghi REQUEST_CONFLICT thay vì nuốt như duplicate. Nếu đề nghị chuyển sang FULL nhưng partition B chưa được chứng minh đầy đủ, HOLD nhánh snapshot độc lập; không áp xóa vì vắng mặt lên L1/L2.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | C0 và L1/L2 đúng hợp đồng | Chỉ load hai request trong hàm | Active vẫn5 dòng/VND11000/USD5000 minor; inbound2 request/8 event |
| AC2 | Hai request đã load, cut0 | Tính activation L1 rồi L2 | Cut1/2 đúng thứ tự; C1/C2 toàn K và payload khớp mục5 |
| AC3 | C1 và e5/e6/e8 | Đối chiếu contribution và nhóm sau A2 | e5 có hai phía đúng nhóm, e6 không contribution, e8 có OLD0; C2 có3 nhóm đúng |
| AC4 | C2 và literal manifest độc lập | So từng contribution rồi bridge | Đủ10 đóng góp; net VND6000/USD1500 minor; C0+net=C2 từng currency, không cộng chéo |
| AC5 | Request lặp hoặc bản L1 đổi amount | Kiểm outcome và state trước/sau | Bản lặp không đổi; bản đổi bị REQUEST_CONFLICT; không thêm receipt/log |
| AC6 | Chỉ có PASS oracle, không có evidence SAP thật | Đọc kết luận bàn giao | PASS_LOGIC_FIXTURE; runtime/quyền/đích thật chưa kiểm, không ghi đã activation SAP |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi một ô “activate thành công” cho cả metadata và dữ liệu | Định nghĩa có hiệu lực không chứng minh request mới đã vào active | Tách revision metadata, load membership, activation receipt và cut; C0 sau load vẫn là C0 |
| Áp “chưa activation thì chưa thấy” cho Data Mart | Dùng hợp đồng Standard cho biến thể reporting/compression khác | Xác minh loại và modeling properties trước; đánh giá Data Mart bằng hợp đồng riêng, không dùng oracle A005 để suy |
| Cộng current với các after-image | Nhầm ảnh trạng thái thành delta số học; A thành33000 thay11000 | Dùng AFTER thay payload theo K/thứ tự đã chốt; kiểm snapshot C1/C2 trước tổng |
| Chỉ lưu net−1000 ở D2 khi A đổi nhóm | Nhóm cũ D1 vẫn mang12000; currency total đúng nhưng phân bổ sai | Đảo OLD A/D1−12000 rồi NEW A/D2+11000; so từng contribution và nhóm |
| Bỏ C hoặc e8 vì tiền bằng0 | Mất danh tính zero ở C1 hoặc giữ thừa C ở C2 | So tập K theo từng cut; giữ e8 OLD C/0 trong manifest, không đồng nhất với no-op e6 |
| Kết luận request lặp nào cũng an toàn hoặc cứ thử lại khi chưa rõ | ID/payload xung đột và request mới có thể không thuộc cùng hợp đồng replay | So fingerprint và namespace; tách DUPLICATE_LOAD, REQUEST_CONFLICT và tải mới, không tự chạy lại SAP |
| Dùng FULL thiếu partition để chứng minh dòng đã xóa | Thiếu dữ liệu bị diễn giải thành biến mất nghiệp vụ | Chỉ xét Snapshot Support khi đủ cùng scope/cut/filter và cấu hình phù hợp; thiếu bằng chứng thì HOLD |
| Hứa rollback request đã activated cho mọi aDSO | Bỏ qua Write Change Log, thứ tự, đích phụ thuộc và compression | Scope khả năng theo Standard có Write Change Log/tài liệu release; Data Mart sau compression không được hứa xóa riêng request tương đương |

## Bài thực hành

Mỗi bài chỉ dùng fixture tổng hợp. Không cần môi trường SAP, quyền quản trị hoặc dữ liệu thật. Làm phần đề trước, sau đó mới đối chiếu lời giải.

### Bài 1. Chốt đúng bước còn thiếu

**Đầu vào:** cấu hình Standard của bài, L1/L2 đã load, current vẫn ở C0. Một người kết luận “thiếu dữ liệu do source chưa gửi” vì báo cáo chưa có F.

**Yêu cầu:** viết nhận định không quá 8 dòng, tách điều đã biết và điều chưa xác minh. Nêu trạng thái đúng của inbound, cut và tiền trong current.

**Đầu ra:** một bảng ba trạng thái load/activation/nghiệp vụ, kèm ba loại bằng chứng cần có trước khi kết luận nguyên nhân. Không đề xuất chạy request thật.

### Bài 2. Tính C1 và C2

**Đầu vào:** C0 và hai request ở mục 4. Không dùng output oracle.

**Yêu cầu:** lập từng current snapshot, số dòng và tổng theo tiền tệ sau A1/A2. Giải thích dấu của việc xóa B và sự tồn tại của E.

**Đầu ra:** hai bảng đủ K/payload hoặc ký hiệu tham chiếu đầy đủ, hai phép tính VND/USD và danh sách khóa xuất hiện/biến mất.

### Bài 3. Kiểm chuyển nhóm của A

**Đầu vào:** C1, e5 và e6. Một thiết kế chỉ phát contribution VND=-1000 ở department D2 cho thay đổi e5; các event còn lại xử lý đúng như fixture.

**Yêu cầu:** chỉ ra vì sao tổng tiền cuối có thể đúng nhưng báo cáo department sai. Viết contribution cần thiết của e5, giải thích e6.

**Đầu ra:** số tiền D1/D2 trước–sau, hai contribution cho A và kết luận về thiết kế chỉ giữ một chênh lệch tiền.

### Bài 4. Xử lý zero và no-op

**Đầu vào:** C1 có dòng C bằng 0 VND, L2 có e6/e8. Xét hai đề xuất độc lập vì “đều không tác động tiền”: (a) bỏ C khỏi snapshot C1; (b) giữ C1 chuẩn nhưng bỏ e8 khỏi L2. Sau đó xét thêm trường hợp làm cả hai việc cùng lúc.

**Yêu cầu:** nêu hai sai lệch khác nhau ở tập current và manifest ứng viên. So sánh no-op e6 với DELETE e8; không nới guard của request để tạo kết quả sai.

**Đầu ra:** các count/sum bị thay đổi hoặc không thay đổi, cùng tiêu chí bắt lỗi không dựa vào SUM.

### Bài 5. Phân biệt replay và xung đột

**Đầu vào:** L1 đã load; phiên bản nhận lại thứ nhất giống hệt L1, phiên bản thứ hai đổi e1 thành 12001. Sau C2 lại yêu cầu activation L2.

**Yêu cầu:** dự đoán kết quả ba trường hợp theo mã, nêu fingerprint/state có đổi không. Giải thích vì sao kết luận không tự áp dụng cho tải lại bằng request SAP mới.

**Đầu ra:** ba outcome/mã lỗi, ba quyết định và một đoạn giới hạn bằng chứng.

### Bài 6. Completeness của một FULL

**Đầu vào:** ca độc lập A=100/B=50; nhận A=120, chưa có bằng chứng partition B hoàn chỉnh. Người gửi gọi đó là FULL mới và muốn coi B đã xóa.

**Yêu cầu:** đánh giá hai giả định “đủ cùng scope” và “thiếu partition”. Không trộn dữ kiện này vào fixture A005.

**Đầu ra:** hai tổng giả định 120/170, điều kiện cho từng kết luận, phần bằng chứng thiếu và trạng thái chờ xác minh phù hợp.

### Bài 7. Bắt sai bù trừ

**Đầu vào:** từ C2, giảm A đi 100 và tăng F thêm 100; hoặc giảm 100 contribution đầu và tăng 100 contribution thứ hai.

**Yêu cầu:** xác định phép kiểm nào vẫn khớp, phép nào phải lỗi. Cho biết trường hợp tiền ở cùng department có làm group SUM đủ mạnh không.

**Đầu ra:** hai ma trận “chỉ số khớp/bằng chứng sai”, nêu explicit payload và từng contribution cần đối chiếu.

### Bài 8. Biên bản bàn giao có giới hạn

**Đầu vào:** toàn bộ kết quả mô hình, không có log hay quyền SAP thực tế. Người xem chỉ được nhận dữ liệu tổng hợp của bài.

**Yêu cầu:** viết biên bản không quá 14 dòng với cấu hình, scope, cut, membership L1/A1–L2/A2, current, manifest, phần chưa kiểm và quyết định.

**Đầu ra:** một biên bản không dùng từ “đã chạy SAP”, không có bí mật hoặc link nội bộ, và một mục yêu cầu bổ sung bằng chứng nếu cần nghiệm thu vận hành thật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở gợi ý cho tám bài thực hành</summary>

### Đáp án 1

Đã load hai request vào inbound giả lập, tổng 8 event; active vẫn C0, gồm 5 dòng, VND 11000 và USD 5000 minor. Chưa có activation receipt, vì vậy chưa có cơ sở đòi current Standard phải có F. Cũng chưa đủ chứng cứ kết luận source thiếu. Cần cấu hình có hiệu lực, membership/trạng thái activation và snapshot/report scope tương ứng. Tất cả chỉ là kết quả mô hình; không đề nghị tự chạy bước thật.

### Đáp án 2

C1={A,C,D,E,F}; C2={A,D,E,F,G}. Sau A1, B bị xóa và F mới vào; A là 12000 VND, D là 6500 USD minor, E là 3000 VND, C bằng 0, F là 4000 VND. Tổng là VND 19000 và USD 6500 minor. Sau A2, A thành 11000 ở D2, C không còn, G là -1000 ở D3; tổng là 17000 và 6500 theo hai tiền tệ. Xóa B âm làm VND tăng 2000. E không có trong request thay đổi nhưng vẫn tồn tại; không có quy tắc xóa vì vắng mặt ở đây.

### Đáp án 3

C1 có D1=12000, D2=4000 VND. e5 cần OLD A/D1=-12000 và NEW A/D2=11000, nên C2 không còn nhóm D1 và D2=15000. Chỉ ghi -1000 ở D2 làm D1 vẫn 12000 và D2 còn 3000; tổng VND có thể vẫn 17000 nhưng phân bổ sai. e6 giữ F ở 4000, D2, nên không tạo contribution theo hợp đồng oracle. Không khẳng định đây là số dòng vật lý trong change log thật.

### Đáp án 4

Bỏ C ở C1 làm 5→4 dòng nhưng tổng vẫn 19000/6500 theo hai tiền tệ. Với ứng viên bỏ tác động của e8 nhưng giữ C1 chuẩn, C chưa được xóa ở C2, khiến current có 6 dòng dù tiền đúng. Nếu vừa bỏ C sớm vừa bỏ tác động e8, C2 có thể lại đúng 5 dòng nhưng C1 và lịch sử đóng góp vẫn sai. Đây là so artifact sai với expected; nếu thực sự bỏ event khỏi request oracle thì COUNT phải chặn trước activation. Trong manifest chuẩn, e8 có OLD C/0; e6 không có contribution vì cùng payload vẫn giữ dòng F. Một trường hợp xóa danh tính; trường hợp kia không thay đổi payload của danh tính đang có. So K theo từng cut và manifest theo event phân biệt được; SUM cuối không phân biệt.

### Đáp án 5

L1 giống hệt trả DUPLICATE_LOAD và state không đổi; L1 cùng ID nhưng amount=12001 trả REQUEST_CONFLICT, state đầu vào bất biến. Activation L2 sau C2 trả ALREADY_ACTIVATED, không thêm log/receipt. Đây là quy tắc do hàm viết ra trên cùng namespace request. SAP có quản lý request và quy trình riêng; một tải mới với ID khác có thể không phải duplicate và có thể làm thay đổi dữ liệu tùy ngữ nghĩa. Không tự thử lại trên hệ thống thật.

### Đáp án 6

Nếu một FULL đã được xác minh đủ cùng scope và đáp ứng cấu hình phù hợp, tập mới A=120 có thể biểu diễn B không còn; tổng là 120. Nếu partition B còn thiếu thì chưa chứng minh B đã xóa; khi xác minh B=50 vẫn tồn tại, tổng là 170. Hiện chưa có completeness nên HOLD, không đánh DELETE. Giữ bằng chứng scope/cut/partition và điều kiện hoàn chỉnh, không dùng một nhãn FULL thay cả hồ sơ.

### Đáp án 7

Đổi A−100/F+100 cùng D2 giữ row count, tập K, tổng VND/USD và tổng D2, nhưng payload từng K sai. Đổi contribution đầu −100/thứ hai +100 giữ số contribution và tổng theo tiền tệ/nhóm, nhưng literal manifest sai ở hai dòng. Phải so toàn payload của current và từng contribution gồm load/event/side/K/group/currency/signedMinor. Không lấy group SUM làm phép chứng minh đủ.

### Đáp án 8

Một biên bản mẫu:

```text
Case A005; cấu hình tổng hợp CFG-A005-v1.
Standard cần activation, dùng Write Change Log; AFTER thay payload.
Scope LAB_S4/client 100/năm 2026/company 1000,2000.
C0: 5 dòng; VND 11000, USD 5000 minor.
L1 gồm e1–e4, đủ 4 event; A1 đưa C0→C1.
L2 gồm e5–e8, đủ 4 event; A2 đưa C1→C2.
C1: 5 dòng; VND 19000, USD 6500 minor; L2 còn chờ.
C2: 5 dòng; VND 17000, USD 6500 minor; inbound hết.
K cuối A,D,E,F,G; từng payload khớp expected độc lập.
Manifest có 10 signed contribution, gồm OLD C/0 và không có e6.
C2 groups: 1000/D2/VND 2/15000; 1000/D4/USD 1/6500; 2000/D3/VND 2/2000.
PASS mô hình bộ nhớ; SAP runtime/quyền/hiệu năng/đích thực chưa kiểm.
Không có hành động tải, activation, rollback, cấu hình hoặc phát hành thật.
```

Muốn nghiệm thu vận hành, cần bằng chứng đúng release/cấu hình, request membership, nguồn đầy đủ/cùng cut, kết quả qua giao diện được hỗ trợ và phạm vi quyền/người xem đã được phê duyệt. Không bổ sung những xác nhận này bằng cách sửa lời biên bản.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số load request, activation receipt, event và contribution không được dùng thay nhau?
2. Nếu metadata vừa activation thành công, điều gì còn thiếu trước khi nói dữ liệu mới đã sẵn sàng cho báo cáo Standard?
3. Một event mới có payload bằng trước có nhất thiết là duplicate không? Vì sao cần tách hai khái niệm?
4. Vì sao một nhóm vắng ở C2 khác với nhóm có tổng0 dù currency total có thể giống nhau?
5. Màu trạng thái request và cut của đích phía sau trả lời hai câu hỏi nào khác nhau?
6. Vì sao clone và fingerprint trong oracle không chứng minh transaction hoặc khả năng phục hồi của SAP?
7. Khi đánh giá khả năng rollback, vì sao chỉ tên “aDSO” và một link tài liệu chung chưa đủ?

<details>
<summary>Mở gợi ý cho bảy câu tự kiểm tra</summary>

1. Chúng đếm đối tượng khác nhau: hai load request, hai activation receipt, tám event và mười contribution trong fixture. Một event sửa có thể có OLD/NEW, no-op không có contribution; ánh xạ activation/load cũng không luôn một–một ngoài bài.
2. Cần cấu hình có hiệu lực, membership/trạng thái load và activation dữ liệu, active snapshot đúng cut cùng phạm vi báo cáo. Metadata chỉ mô tả định nghĩa, không chứng minh thay đổi vừa nạp đã được xử lý.
3. Không. e6 có danh tính mới ở L2 nhưng cùng payload F, nên được xử lý mà không sinh contribution. Duplicate của bài phải là nhận lại cùng request có fingerprint giống; dùng payload bằng nhau làm dedup có thể bỏ lịch sử tiếp nhận hợp lệ.
4. Nhóm vắng không có thành viên, nhóm tổng0 có thể chứa một hoặc nhiều dòng zero hay bù trừ. Giữ tập nhóm và count cùng payload giúp phân biệt nghiệp vụ; SUM riêng lẻ không làm được.
5. Trạng thái request mô tả công đoạn theo monitor và cấu hình; cut đích nói phần dữ liệu đích đã phản ánh. Có activation C2 ở một tầng không tự chứng minh đích đã tiêu thụ đủ delta cùng cut hoặc người xem thấy đúng scope.
6. Clone/fingerprint chỉ kiểm tính bất biến của input đã định trong hàm thuần và biểu diễn JSON. Chúng không thử lưu bền, khóa, đồng thời, crash hoặc quy trình phục hồi SAP, nên không được nâng kết luận thành bảo đảm vận hành.
7. Cần đúng biến thể, release/properties, Write Change Log nếu phù hợp, request đã/chưa activation, thứ tự và đích phụ thuộc. Standard có log và Data Mart đã compression không có cùng phạm vi request deletion; tài liệu mô tả khả năng cũng không cấp quyền thực hiện.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi đúng biến thể/release/revision và tách metadata activation khỏi data activation; chưa có evidence thật được đánh chưa xác minh.
- [ ] Hợp đồng A005 xác định Standard cần activation/Write Change Log, AFTER overwrite và DELETE tường minh, không áp sang Data Mart.
- [ ] K có đủ source/client/company/year/doc/item dạng chuỗi; payload giữ department/currency/amountMinor và quy ước minor chỉ thuộc lab.
- [ ] L1/L2 cùng scope/config, đủ4 event mỗi request; complete không bị hiểu là FULL và E không bị xóa vì vắng request.
- [ ] Sau load, inbound2 request/8 event nhưng active vẫn C0:5 dòng, VND11000/USD5000 minor.
- [ ] Membership L1→A1/C1 và L2→A2/C2 có thứ tự; C1 còn L2 chờ và C2 không còn inbound.
- [ ] C1/C2 toàn K và payload đúng literal, cùng5 dòng nhưng tập khóa khác; B vắng/F có ở C1, C vắng/G có ở C2.
- [ ] Tiền C1=VND19000/USD6500 và C2=VND17000/USD6500 minor được giữ riêng; không có tổng tiền chéo currency.
- [ ] Manifest đủ10 contribution đúng từng load/event/side/K/nhóm/dấu; e2+2000, e5 hai phía, e6 no-op và e8 OLD0 được phân biệt.
- [ ] Nhóm C2 đúng2/15000VND,1/6500USD,2/2000VND theo danh tính mục6.2; các ca bù trừ hoặc mất zero không qua đối chiếu toàn dòng.
- [ ] Replay/conflict/order/incomplete/scope/type/delete lỗi có quyết định rõ và input bất biến trong oracle; không suy thành dedup/transaction SAP.
- [ ] Kết luận tách PASS fixture khỏi runtime/quyền/đích thật; FULL thiếu partition không chứng minh xóa, rollback Standard có log không được hứa tương đương Data Mart sau compression.

## 11. Kết luận

Kích hoạt dữ liệu chỉ có ý nghĩa khi biết cấu hình nào yêu cầu nó, request nào đang được xử lý và trạng thái nào người dùng cần đọc. Với Standard của bài, load L1/L2 chưa làm current rời C0; activation lần lượt tạo C1/C2. Với Data Mart, cùng từ activation lại gắn với compression, vì vậy phải tách hai ngữ cảnh.

Bằng chứng đáng tin cậy đi từ từng chứng từ đến current snapshot, nhóm báo cáo, signed contribution và liên hệ load–activation. Năm dòng ở cả ba cut hay tổng tiền đúng đều có thể che thay đổi khóa, dòng zero, nhóm department hoặc lỗi bù trừ. Oracle giúp kiểm hợp đồng tổng hợp ấy, không cấp quyền thao tác và không thay thế kiểm chứng SAP thật.

## Tài liệu tham khảo

Các nguồn SAP sau hỗ trợ khái niệm, không cung cấp fixture hoặc chứng nhận runtime của bài. Giao diện, thuộc tính, điều kiện và giới hạn phải đối chiếu đúng sản phẩm/release/SPS của môi trường thật; trang Learning hoặc đường dẫn latest không tự chứng minh phù hợp mọi phiên bản.

1. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): vai trò inbound/active/change log và cập nhật theo khóa.
2. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): ảnh cập nhật, request và activation.
3. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): phân biệt load/activation request và giới hạn theo loại aDSO.
4. [SAP Learning: Using the Data Mart DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-data-mart-datastore-object_d21a87ca-4002-418e-a69b-acb3148565d1): reporting và compression của Data Mart.
5. [SAP Learning: Using the Staging DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-staging-datastore-object_a30e2276-93ca-4082-9650-28b11d3140df): Inbound Queue Only, không áp chung quy trình Standard.
6. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): ý nghĩa dạng ảnh, phương thức cập nhật và serialization.
7. [SAP Learning: Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97): phạm vi FULL nhất quán và Snapshot Support.
8. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): modeling properties, giao diện và phạm vi phục hồi Standard có change log.
