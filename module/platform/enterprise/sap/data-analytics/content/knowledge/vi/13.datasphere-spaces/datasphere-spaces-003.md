# Phân bổ dung lượng và kiểm tra hạn mức của space

> **Trọng tâm bài học:** Lập đề xuất dung lượng cho space bằng số đo đúng phạm vi, tăng trưởng và đỉnh đồng thời, rồi kiểm lại cả tài nguyên lẫn chứng từ. **Nguyên tắc cốt lõi:** Quota lưu trữ không tạo thêm tài nguyên tenant và không thay giới hạn xử lý; chỉ chấp nhận phương án khi từng cửa space, tenant, runtime và dữ liệu có bằng chứng riêng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt disk, memory storage và processing memory; ghi đúng phạm vi tenant hoặc space và đơn vị của từng số đo.
2. Tính trạng thái ổn định, đỉnh, tăng trưởng, khoản bao hàm và dự phòng mà không cộng trùng.
3. Đối chiếu quota đề xuất với nhu cầu FIN và kiểm headroom tenant theo Usable cùng chính sách đã chốt.
4. So hai lịch chồng lấn, nhận ra cửa runtime còn thiếu và không dùng quota storage để kết luận một lỗi OOM đã hết.
5. Kiểm tập khóa, chứng từ và amount theo từng currency để bác bỏ cách giảm dung lượng làm sai sản phẩm dữ liệu.
6. Lập hồ sơ đề xuất có điều kiện, ngoại lệ, người xác nhận và tiêu chí kiểm lại sau thay đổi được duyệt.

Một space còn trống 80 GB không có nghĩa lượt nạp tiếp theo chắc chắn chạy được. Dữ liệu mới, bản dựng lại trong lúc chuyển đổi, bộ nhớ xử lý và phần đĩa còn lại của tenant có thể đặt ra các giới hạn khác nhau. Ngược lại, một lỗi bộ nhớ khi chạy truy vấn chưa chứng minh quota lưu trữ của space quá nhỏ.

Trong chương **Không gian Datasphere**, bài này đi từ câu hỏi “cần bao nhiêu dung lượng cho sản phẩm dữ liệu?” tới một hồ sơ phân bổ có thể kiểm tra. Đích đến vẫn là số liệu từ chứng từ SAP: việc tăng quota, điều chỉnh lịch nạp hoặc thay cách lưu phải giữ đúng phạm vi, khóa và số tiền của sản phẩm dữ liệu được dùng tiếp trong báo cáo.

**Phạm vi thực hành:** toàn bộ tenant, space, đối tượng, chứng từ, thời điểm, lượng GB và nhật ký dưới đây đều là dữ liệu tổng hợp. Các phép tính là bài tập lập kế hoạch, không phải kết quả đo một tenant SAP. Mã JavaScript chỉ xử lý hằng số cục bộ, không kết nối, tạo space, chỉnh quota, xóa dữ liệu, cấp quyền hay chạy tác vụ SAP. Các bước giao diện là mô tả để nhận diện bằng chứng trong một sandbox đã được phép, không phải yêu cầu người học thay đổi môi trường thật.

## 1. Đầu ra cần có trước khi đề nghị thêm tài nguyên

Một đề nghị tốt không chỉ ghi “tăng disk lên 380 GB”. Nó cần trả lời được:

- Dung lượng đang nói tới là của tenant, một space, dữ liệu lưu hay bộ nhớ xử lý?
- Số đo được chụp lúc nào, có cùng đơn vị, bộ lọc và phạm vi không?
- Tăng trưởng sau lưu giữ là bao nhiêu; điều gì tạo đỉnh trong lúc nạp lại?
- Đối tượng nào thực sự tạo bản sao và phần nào chỉ là tham chiếu?
- Tăng quota giải quyết cửa kiểm nào, còn cửa nào chưa có bằng chứng?
- Ai được phép thay đổi, ai duyệt dữ liệu và ai xác nhận số liệu sau thay đổi?

Người học cần lập được ba sản phẩm: bảng phân bổ hiện tại/đề xuất, dự báo có giả định và hồ sơ nghiệm thu chứa cả kiểm tài nguyên lẫn kiểm dữ liệu. Đây không phải bài hướng dẫn mua thêm tài nguyên hay tối ưu mọi truy vấn HANA. Khi thiếu số đo cho một tài nguyên, giữ trạng thái **chưa đủ bằng chứng**, không dùng một tài nguyên khác làm đại diện.

## 2. Tách đúng các lớp dung lượng

### 2.1. Một từ “memory” có thể chỉ hai câu hỏi khác nhau

Với space dùng **SAP HANA Database (Disk and In-Memory)**, cấu hình lưu trữ phân biệt disk và memory storage. Tài liệu SAP nêu rõ quota memory ở phần này dành cho lưu dữ liệu, không phải bộ nhớ xử lý statement; memory được phân bổ không được lớn hơn disk được phân bổ. Bỏ chọn **Enable Space Quota** không làm tài nguyên vô hạn: space vẫn dùng chung giới hạn tenant. Các thuộc tính này không áp dụng nguyên xi cho file space. Xem [Allocate Storage to a Space](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/f414c3d62bfe49b38e2cfdd7b4e7d786.html).

Khi ghi biên bản, không dùng một cột chung tên `MEMORY` rồi đặt mọi số vào đó. Bảng hợp đồng của bài dùng các tên phân tích sau; chúng **không phải tên cột API của SAP**.

| Tên dùng trong hồ sơ học tập | Đo hoặc mô tả điều gì | Không được suy ra |
|---|---|---|
| Tenant disk total / usable | Giới hạn đĩa và phần khả dụng theo màn hình giám sát tương ứng | Mọi GB đều sẵn cho bảng nghiệp vụ |
| Space disk allocated | Hạn mức lưu trữ disk được gán cho một space | Đã dùng từng ấy GB vật lý |
| Space disk used | Lượng lưu trữ được báo trong đúng phạm vi space | Toàn bộ dung lượng filesystem của tenant |
| Space memory storage allocated / used | Phân bổ và nhu cầu lưu trữ in-memory theo chỉ tiêu được chọn | Bộ nhớ còn lại cho một join hoặc lượt persist |
| Processing memory peak | Đỉnh sử dụng khi thực thi trong khoảng và phạm vi đã biết | Footprint lưu lâu dài của bảng đầu ra |
| Statement/workload limit | Ràng buộc đối với xử lý được cấu hình và có hiệu lực | Phần RAM đã được đặt trước, chắc chắn luôn có |
| Temporary overlap budget | Khoản dự trù riêng của kế hoạch cho giai đoạn cùng tồn tại | Một field quota SAP mặc định có sẵn tên này |

Hai phép so sánh sau có cùng dạng số học nhưng khác ngữ nghĩa:

```text
Storage check:   nhu cầu lưu trữ của space <= quota lưu trữ của space
Execution check: nhu cầu xử lý trong ngữ cảnh chạy <= giới hạn thực thi có hiệu lực
```

Qua phép so thứ nhất không thay thế phép so thứ hai. Cũng không lấy `quota memory - memory storage used` làm số GB mà một statement được phép dùng.

### 2.2. Tài nguyên tenant không phải tổng các quota đã nhập

Quota giúp quản trị phạm vi tiêu thụ; nó không tạo thêm disk vật lý. Bốn space được gán tổng cộng 720 GB không có nghĩa tenant hiện đang ghi 720 GB. Nếu bỏ quota của một space, tổng các quota hữu hạn còn lại càng không đủ biểu diễn rủi ro chung.

Tài liệu **System and Spaces** phân biệt chỉ tiêu filesystem với dữ liệu theo space; phần tenant có thể liên quan DATA, TRACE, LOG và cách tổ chức volume. Tài liệu hiện hành còn mô tả phần đĩa dự phòng bảo vệ tenant. Bởi vậy phải lưu **Used, Usable, Total cùng loại đo**, không tự thay bằng tổng kích thước bảng. Với memory storage, giá trị phục vụ quản lý lưu trữ cũng không nhất thiết bằng số byte đang resident tại một thời điểm. Xem [Monitoring System Disk, Memory, and Performance](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/monitoring-system-disk-memory-and-performance-bce718d.md).

Trong bài, các card đã được người quản trị giả lập xác nhận phạm vi trước khi đưa vào fixture. Với tenant thật, nếu hai card khác nhau 160 GB mà chưa giải thích được phạm vi, ghi “chênh lệch chỉ tiêu cần đối chiếu”, không gọi ngay là rò rỉ hoặc tự xóa dữ liệu để làm chúng bằng nhau.

### 2.3. Space HANA và file space phải có hồ sơ khác

SAP Datasphere có các loại space với mô hình lưu trữ và tài nguyên khác nhau; tài liệu phân biệt HANA database space với SAP HANA Data Lake Files/file space. Xem [Creating Spaces and Allocating Resources](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/2ace657356d54199b0b87d2327b1a70b.html).

Case bên dưới **chỉ** dùng HANA database spaces. Không cộng dung lượng object store, tài nguyên Spark hay dung lượng data lake vào ngân sách này. Một phương án chuyển dữ liệu lịch sử sang nơi khác là thay đổi thiết kế cần kiểm riêng khả năng truy cập, thời gian nạp và đối chiếu; không chỉ là thay một nhãn “cold”.

## 3. Thu bằng chứng trước khi tính

### 3.1. Chốt ngữ cảnh của ảnh chụp

Trước khi điền số vào bảng, đặt một `CAPTURE_ID` và ghi rõ:

1. Tenant tham chiếu, loại space và danh sách space được phép xem.
2. Thời điểm, múi giờ, khoảng lịch sử và độ trễ cập nhật của số đo nếu đã biết.
3. Tên card/cột, đơn vị và cách quy đổi, không chỉ chép số tròn từ ảnh.
4. Quota đang hiệu lực, cấu hình còn ở bản lưu hay đã triển khai, trạng thái space.
5. Tác vụ nào đang chạy, lịch nạp chồng lấn và giai đoạn chuyển dữ liệu.
6. Những trường người học không có quyền xem hoặc không được công cụ ghi nhận.

Một ảnh lấy disk trước lượt nạp, memory sau lượt nạp và quota từ một bản cấu hình chưa có hiệu lực không tạo thành một baseline thống nhất. Có thể lưu ba ảnh, nhưng phải gắn thời điểm và mục đích riêng.

**Quy ước đơn vị của fixture:** mọi GB là GB thập phân, `1 GB = 1.000.000.000 byte`. Khi dùng số từ hệ thống khác, ghi rõ nó là GB hay GiB trước khi cộng. Làm tròn số chỉ để trình bày; tính bằng độ chính xác của dữ liệu thu được. Không mặc định mọi màn hình SAP hoặc công cụ bên ngoài đều có cùng quy tắc trình bày với fixture.

### 3.2. Đi từ tổng tới đối tượng gây tăng

Trong sandbox được phép, người rà soát có thể nhận diện **Space Management → chọn đúng space → Monitor**, rồi kiểm bộ lọc schema, storage type và bảng chi tiết. Tài liệu SAP mô tả khả năng xem tên bảng, schema, record count và storage used; cần để ý cả replica trong phạm vi giám sát thích hợp. Xem [Monitor Your Space Storage Consumption](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/94fe6c13f6a340288cd50ee355566591.html).

Bảng phân tích nên giữ được đường nối từ hiện tượng “tăng 24 GB” tới một thay đổi được biết:

| Bằng chứng | Ví dụ câu hỏi | Kết luận chưa được phép |
|---|---|---|
| Danh sách đối tượng và loại lưu | View mới chỉ logic hay có dữ liệu persisted? | Cứ tạo view là nhân toàn bộ dữ liệu |
| Hai ảnh cùng phạm vi | Đối tượng tăng trong lúc tác vụ nào chạy? | Tăng cùng thời điểm đồng nghĩa chắc chắn là nguyên nhân |
| Nhật ký lượt nạp | Lượt đó thành công, thất bại hay có retry? | Thất bại là không còn tác động dung lượng nào |
| Số dòng và bộ khóa | Bản dựng lại có giữ trùng batch cũ không? | Nhiều GB hơn chắc chắn có nhiều chứng từ hợp lệ hơn |
| Hợp đồng lưu giữ | Bản trước còn cần để truy vết hay chuyển đổi? | Thấy bản cũ là được xóa ngay |

Không cần đọc nội dung chứng từ thật để lập hồ sơ dung lượng ban đầu. Dùng metadata và số kiểm soát tối thiểu được cho phép. Nếu cần dữ liệu để xác nhận tính đầy đủ, chỉ lấy phạm vi đã duyệt; không tạo tài khoản rộng quyền hoặc xuất toàn bộ tenant.

### 3.3. Tách số thiếu khỏi số không

Tài liệu Task Logs mô tả đỉnh memory của tác vụ và các điều kiện để thông tin này xuất hiện. Một ô không có số có thể do loại tác vụ hoặc điều kiện ghi nhận, không phải chứng cứ tác vụ dùng 0 GB. Xem [Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md).

Trong hồ sơ học tập, dùng ba trạng thái riêng:

- `OBSERVED`: có số đo và ngữ nghĩa đã xác nhận.
- `ESTIMATED`: có mô hình/giả định và phạm vi sai số, chưa phải đo thực.
- `UNKNOWN`: chưa đủ dữ liệu; cửa liên quan chưa được đánh dấu đạt.

Ví dụ, disk cuối lượt nạp quan sát được 292 GB không đo được đỉnh 342 GB nếu công cụ chỉ lấy mẫu sau khi tác vụ kết thúc. Dự báo 342 vẫn có ích nhưng phải giữ nhãn ước tính và điều kiện kiểm lại.

### 3.4. Luồng quyết định trước khi nhận đề xuất

```mermaid
flowchart TD
    A["Chốt CAPTURE_ID, loại space và quyền xem"] --> B["Xác nhận metric, phạm vi, đơn vị và thời điểm"]
    B --> C["Tính stable, growth và overlap của FIN"]
    C --> D["So ngân sách với quota storage đề xuất"]
    D --> E["Tính physical peak tenant trên cùng phạm vi"]
    E --> F["So headroom với Usable và chính sách nội bộ"]
    F --> G["Kiểm lịch đồng thời và giới hạn processing riêng"]
    G --> H["Đối chiếu D1: khóa, amount, currency và quyền"]
    H --> I{"Mỗi cửa có đủ bằng chứng và đạt?"}
    I -->|"Có"| J["Ghi đề xuất có điều kiện và chủ xác nhận"]
    I -->|"Chưa"| K["Giữ ngoại lệ, không tự tăng quyền hay xóa dữ liệu"]
    J --> L["Sau thay đổi được duyệt: đọc lại và kiểm cùng hợp đồng"]
    K --> B
```

Mỗi ô là một câu hỏi kiểm chứng, không phải lệnh thực thi trên tenant. Một cửa thiếu metric phải giữ chưa xác minh; kết quả tính đúng của các cửa còn lại không bù được phần thiếu đó. Luồng cũng ngăn việc đi thẳng từ cảnh báo storage tới thay quota khi nguyên nhân nằm ở processing hoặc dữ liệu bị nạp lặp.

## 4. Fixture CAP-03: mở rộng sản phẩm dữ liệu tài chính

### 4.1. Câu hỏi và chính sách của tình huống

Nhóm FIN muốn thêm một lớp persisted phục vụ báo cáo chứng từ sau đối soát. Trong bảy ngày tới, dữ liệu nguồn tiếp tục tăng và có một lượt dựng lại. Nhóm phải đề nghị quota cho space `FIN`, đồng thời bảo vệ tenant dùng chung với `SALES`, `REF` và `LAB`.

Dữ kiện dưới đây là **hợp đồng bài tập**, không phải thông số chuẩn của SAP:

| Thuộc tính | Giá trị của CAP-03 |
|---|---|
| Thời điểm baseline S1 | 2026-12-01 08:00 UTC+7, ảnh chụp giả lập đã chốt |
| Loại lưu trữ | Bốn HANA database spaces, đều bật quota |
| Kỳ dự báo | 7 ngày, từ baseline; một lượt thêm persistence trong kỳ |
| Tenant disk Total / Usable | 1.000 / 850 GB, lấy như hai trường độc lập đã xác nhận |
| Tenant physical Used tại S1 | 660 GB, cùng phạm vi với Usable |
| Tenant memory cấu hình | 256 GB, chỉ là thông tin nền, không phải RAM tự do cho FIN |
| Mức dự phòng vận hành tenant của nhóm | Còn ít nhất 50 GB dưới Usable sau dự báo đỉnh |
| Mức dự phòng thiết kế space FIN | Disk thêm 20 GB; memory storage thêm 12 GB |
| Cảnh báo nội bộ | Tỷ lệ dùng storage quota từ 80% cần xem xét, không phải lệnh dừng SAP |
| Hành vi vượt giới hạn | Không cố tình tái hiện; dùng số giả lập và quy trình quản trị |

Tài liệu System Monitor được dẫn ở mục 2.2 hiện mô tả dự phòng disk 15%, tương ứng Usable 85% trong trường hợp của tài liệu. CAP-03 cho sẵn cặp 1.000/850 để tính; **không tự trừ thêm 150 GB một lần nữa**. Quy tắc còn 50 GB của nhóm là lớp thận trọng riêng, không phải một phần cộng thêm vào dung lượng thực dùng và cũng không phải ngưỡng SAP mặc định.

### 4.2. Phân bổ và lượng đang dùng

| Space | Disk allocated, GB | Disk used, GB | Memory storage allocated, GB | Memory storage used, GB |
|---|---:|---:|---:|---:|
| FIN | 320 | 240 | 80 | 48 |
| SALES | 240 | 180 | 60 | 36 |
| REF | 100 | 60 | 20 | 12 |
| LAB | 60 | 20 | 10 | 4 |
| Tổng trên đúng bốn space | 720 | 500 | 170 | 100 |

Những số có thể suy trực tiếp:

```text
FIN disk quota headroom hiện tại = 320 - 240 = 80 GB
FIN disk utilization hiện tại   = 240 / 320 = 75%
FIN memory storage utilization = 48 / 80 = 60%
Tenant physical headroom        = 850 - 660 = 190 GB
```

Không có phép suy “FIN có 80 GB headroom nên tenant cũng còn đúng 80 GB”. Tương tự, `660 - 500 = 160 GB` chỉ là chênh giữa hai phạm vi đo của fixture. Không tự gán toàn bộ 160 cho audit log, bản sao hoặc dữ liệu rác khi chưa có bảng phân rã tương ứng.

### 4.3. Thay đổi dự kiến của FIN và tenant

| Thành phần dự báo | Disk, GB | Memory storage, GB | Cách đọc |
|---|---:|---:|---|
| FIN tăng ròng sau lưu giữ trong 7 ngày | 28 | 4 | Phần tăng thêm, đã trừ phần giảm hợp lệ theo giả định bài |
| FIN thêm lớp persisted mới | 24 | 16 | Dữ liệu mới lưu thêm, không bao gồm trong dòng tăng ròng |
| FIN overlap lưu trữ trong thiết kế bảo thủ | 50 | Không cộng vào đây | Khoản disk đỉnh giả lập khi có bản dựng lại, không phải processing memory |
| Dự phòng thiết kế FIN | 20 | 12 | Khoản an toàn của kế hoạch, không phải dữ liệu đã ghi |
| Toàn tenant tăng vật lý được giữ lại | 72 | Không dùng dòng này để suy RAM | Gồm FIN 52 và các space khác 20, không cộng thêm FIN 52 lần nữa |
| Overlap disk toàn tenant, lịch A | 70 | Không dùng dòng này để suy RAM | Đã bao gồm phần FIN 50; không cộng 70 + 50 |
| Overlap disk toàn tenant, lịch B | 30 | Không dùng dòng này để suy RAM | Lịch nối tiếp được giả định có đỉnh đồng thời tối đa 30 |
| Khoản bất định disk ở tenant | 30 | Không dùng dòng này để suy RAM | Dự trù bổ sung cho dự báo, không tính vào Used hiện tại |

Để tái lập khoản overlap disk, fixture giả định có hai pha tạm của FIN: F cần 30 GB và P cần 20 GB; phần tạm của các space khác là 20 GB. Lịch A cho chúng cùng tồn tại nên thành 70 GB, riêng FIN là 50. Lịch B tách các pha disk, giải phóng đúng phần tạm đã hoàn tất trước pha kế tiếp nên đỉnh còn 30 GB. Đây là điều kiện thiết kế phải được xác nhận, không phải cứ đổi giờ bắt đầu là tự đạt; nếu bản tạm cũ bắt buộc còn tồn tại khi bản mới được dựng, phải tính lại overlap.

Giả định tăng ròng FIN 28 GB có căn cứ học tập là 4 GB/ngày × 7 ngày. Nó không được suy từ 7 dòng chứng từ mẫu ở phần sau. Kích thước nén, chỉ mục, partition, bản lưu và dữ liệu ở mức chi tiết khác có thể làm quan hệ byte/dòng thay đổi. Với hệ thống thật phải đo trên workload đại diện, không dùng fixture nhỏ làm công thức sizing sản xuất.

Mọi thành phần ở bảng này phải có nhãn “thêm” hay “đã nằm trong” để không cộng trùng. Nếu không biết overlap đã nằm trong Used hay chưa, chưa thể dùng công thức hiện tại; phải lấy lại baseline hoặc điều chỉnh mô hình.

## 5. Tính nhu cầu ở cả space lẫn tenant

### 5.1. FIN không chỉ cần lượng ổn định sau nạp

Từ dữ kiện CAP-03:

```text
FIN disk ổn định cuối kỳ     = 240 + 28 + 24 = 292 GB
FIN disk đỉnh bảo thủ        = 292 + 50 = 342 GB
FIN disk ngân sách thiết kế  = 342 + 20 = 362 GB

FIN memory storage cuối kỳ   = 48 + 4 + 16 = 68 GB
FIN memory storage ngân sách = 68 + 12 = 80 GB
```

Quota disk 320 đủ cho 292 ở trạng thái ổn định nhưng không đủ cho đỉnh 342. Chỉ nhìn sau nạp sẽ bỏ qua cửa đỉnh. Quota memory storage 80 đủ bằng đúng ngân sách 80 của giả định hiện tại, nhưng 68/80 = 85% đã vào vùng cảnh báo nội bộ. Đây là hai nhận xét khác nhau, không mâu thuẫn.

Đề xuất của case là **disk 380 GB, memory storage 96 GB** cho FIN:

| Phép kiểm thiết kế | Tính toán | Kết luận trong CAP-03 |
|---|---|---|
| Bao phủ ngân sách disk | 380 − 362 = 18 GB | Còn 18 sau cả dự phòng FIN |
| Bao phủ ngân sách memory storage | 96 − 80 = 16 GB | Còn 16 sau cả dự phòng FIN |
| Hình dạng phân bổ | 96 ≤ 380 | Không vi phạm ràng buộc memory allocation so với disk |
| Tỷ lệ disk ổn định | 292/380 ≈ 76,84% | Dưới cảnh báo 80% ở trạng thái này |
| Tỷ lệ memory storage ổn định | 68/96 ≈ 70,83% | Dưới cảnh báo 80% |
| Tỷ lệ disk ở đỉnh bảo thủ | 342/380 = 90% | Cần được nhận diện là đỉnh có kế hoạch, không giả là 76,84% suốt kỳ |

Không có quy tắc SAP “phải chọn 380/96”. Đây là quyết định có chủ ý của tình huống: làm tròn ngân sách lên các mức đủ dự phòng, có số kiểm chứng. Một nhóm chọn số khác cần chứng minh cùng các cửa, chi phí và quyền phê duyệt; không tăng vô hạn để tránh phải hiểu tăng trưởng.

### 5.2. Hai bảng phân bổ hợp lệ chưa chứng minh tenant an toàn

Sau đề xuất, tổng quota trên bốn space là:

```text
Disk allocated mới           = 720 - 320 + 380 = 780 GB
Memory storage allocated mới = 170 - 80 + 96 = 186 GB
```

Các tổng này phục vụ đối chiếu cấu hình. Không coi 780 là physical Used mới. Cũng không suy “256 − 186 = 70 GB là processing memory chắc chắn còn lại”; allocation của storage và memory runtime không có ý nghĩa như hai ngăn RAM độc lập trong một phép trừ đơn giản.

Với **lịch A**, dự báo tenant disk được tính riêng trên cùng phạm vi filesystem:

```text
Physical peak có dự trù A = 660 + 72 + 70 + 30 = 832 GB
Headroom dưới Usable A    = 850 - 832 = 18 GB
Cửa dự phòng của nhóm     = 18 >= 50 ? Không
```

Mặc dù quota disk tổng cộng 780 nhỏ hơn 850, lịch A **không đạt** chính sách headroom của CAP-03. Không lấy 832 so với 1.000 rồi tuyên bố còn 168 GB hoạt động an toàn; Usable đã là giới hạn so sánh trong hợp đồng.

Với **lịch B**, chỉ thay lịch sao cho overlap tenant giảm xuống 30 GB, các dữ kiện khác giữ nguyên:

```text
Physical peak có dự trù B = 660 + 72 + 30 + 30 = 792 GB
Headroom dưới Usable B    = 850 - 792 = 58 GB
Cửa dự phòng của nhóm     = 58 >= 50 ? Có, dư 8 GB so với mức tối thiểu
```

**Kết luận:** đề xuất quota FIN chỉ được đưa tiếp dưới điều kiện lịch B và các giả định còn hiệu lực. 58 GB là headroom sau khoản bất định 30 đã đưa vào dự báo, không được trừ 30 lần nữa. Quota FIN vẫn dùng thiết kế bảo thủ có overlap 50; lịch B là ràng buộc vận hành riêng để bảo vệ tenant. Quota lớn hơn không tự ép mọi tác vụ tuân thủ lịch B.

### 5.3. Dự báo theo ngày phải có chân trời và điều kiện

Nếu chỉ xét xu hướng tăng ròng 4 GB/ngày trên baseline FIN 240, bỏ riêng thay đổi persistence để nhìn tác động của xu hướng:

```text
Ngưỡng cảnh báo nội bộ = 80% × 320 = 256 GB
Đến ngưỡng cảnh báo    = (256 - 240) / 4 = 4 ngày
Đến bằng quota        = (320 - 240) / 4 = 20 ngày
```

Ngày thứ 20 bằng 320; nếu tăng rời rạc đúng 4 GB/ngày, ngày 21 mới vượt 320. Hai mốc này **không** mô tả lịch CAP-03 có thêm persistence và overlap; chúng là một phép thử xu hướng độc lập. Không ghi “còn 20 ngày an toàn” cho toàn bộ kế hoạch.

Dự báo này cũng không phải ngày khóa space thật. Nó chưa xét sự tăng đột biến, retention thay đổi, cách hệ thống đo và hành vi giới hạn cụ thể. Giá trị của nó là chỉ ra nhu cầu kiểm tra trước ngày thứ 4, không phải chờ đến 99% mới xử lý.

## 6. Bộ nhớ xử lý: một cửa riêng của kế hoạch

### 6.1. Runtime peak không phải quota in-memory storage

SAP cung cấp quản lý priority và statement limits theo space hoặc nhóm xử lý; giới hạn có thể chịu ảnh hưởng của tài nguyên tenant đang khả dụng. Tăng chúng tùy tiện có thể ảnh hưởng các workload khác. Xem [Set Priorities and Statement Limits for Spaces or Groups](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Creating-Spaces-and-Allocating-Storage/set-priorities-and-statement-limits-for-spaces-or-groups-d66ac1e.md).

Vì vậy, khi một lượt persist báo lỗi memory, hồ sơ cần giữ workload, thời điểm và phạm vi giới hạn có hiệu lực. Không sửa ngay quota memory storage từ 80 thành 96 rồi báo đã giải quyết OOM. Hai thay đổi đó có thể cùng xuất hiện trong một đề xuất nhưng phải có bằng chứng riêng.

Tài liệu [Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md) lưu ý quá trình persist có thể cần các kết quả trung gian và bị ảnh hưởng bởi độ phức tạp lẫn mức đồng thời. Bản đầu ra nhỏ không chứng minh bộ nhớ xử lý nhỏ.

### 6.2. Fixture R1 chỉ để lập luận về chồng lấn

Đây là **bộ số runtime giả lập độc lập** với các card storage S1. Nó cố ý mô tả những khoản có thể cộng được trong mô hình bài tập: baseline runtime 90 GB chưa gồm ba tác vụ; peak bổ sung của ba tác vụ là các khoản tách biệt. Không trộn 100 GB memory storage used ở mục 4.2 vào tổng này.

| Thành phần R1 | Phạm vi | Peak bổ sung, GB | Lịch A | Lịch B |
|---|---|---:|---|---|
| F: nạp tài chính | FIN | 48 | Chạy cùng P và R | Không chồng P; có thể chồng R |
| P: persist lớp mới | FIN | 40 | Chạy cùng F và R | Không chồng F; có thể chồng R |
| R: tác vụ tham chiếu | REF | 28 | Chạy cùng F và P | Có thể chồng một tác vụ FIN |
| Baseline runtime khác | Ngoài ba peak bổ sung | 90 | Cố định trong mô hình | Cố định trong mô hình |

Giả định bổ sung: giới hạn xử lý tổng cho các statement đồng thời thuộc FIN trong fixture là 80 GB. Đây là con số bài tập do quản trị viên giả lập cung cấp, **không phải mặc định SAP** và không thay việc xác nhận cấu hình thực tế.

```text
A: FIN concurrent = 48 + 40 = 88 GB > 80 GB
A: tổng mô hình   = 90 + 48 + 40 + 28 = 206 GB

B: FIN envelope   = max(48, 40) = 48 GB <= 80 GB
B: tổng mô hình   = 90 + max(48, 40) + 28 = 166 GB
```

Lịch A có thể không đạt cửa FIN dù 206 còn nhỏ hơn tổng memory 256. Lịch B giảm rủi ro chồng lấn theo mô hình, nhưng **166 < 256 chưa phải nghiệm thu runtime**: các peak có thể được lấy khác cách, giới hạn có thể biến đổi và workload khác có thể xuất hiện.

Cộng peak của các tác vụ không cùng thời điểm có thể làm dự báo quá cao; dùng số trung bình của từng tác vụ lại có thể làm quá thấp. Trên dữ liệu thật, cần timeline đồng bộ và ngữ nghĩa metric. Bài không yêu cầu thu trace, bật cấu hình giám sát hay chạy thử nặng trên tenant đang phục vụ báo cáo.

## 7. Tài nguyên phải đi cùng kiểm số liệu nghiệp vụ

### 7.1. Fixture chứng từ dùng làm cửa dữ liệu

Bảy dòng hợp lệ của sản phẩm FIN được chọn từ bảng mười dòng sau. Mọi mã là giả lập. Khóa dòng của fixture là `LINE_ID`; khóa chứng từ gồm `SRC/CLIENT/COMPANY/YEAR/DOC`, không chỉ `DOC`. Các dòng đều cùng snapshot D1 và cùng ledger học tập 0L.

| LINE_ID | SPACE_OWNER | SRC | CLIENT | COMPANY | YEAR | PERIOD | DOC | ITEM | STATE | CURRENCY | AMOUNT |
|---|---|---|---|---|---:|---|---|---|---|---|---:|
| L01 | FIN | SYN | 100 | A100 | 2026 | 011 | D01 | 10 | POSTED | USD | 1000 |
| L02 | FIN | SYN | 100 | A100 | 2026 | 011 | D01 | 20 | POSTED | USD | 200 |
| L03 | FIN | SYN | 100 | A100 | 2026 | 011 | D02 | 10 | POSTED | USD | -100 |
| L04 | FIN | SYN | 100 | A100 | 2026 | 011 | D03 | 10 | POSTED | USD | 0 |
| L05 | FIN | SYN | 100 | A100 | 2026 | 011 | D04 | 10 | POSTED | USD | 300 |
| L06 | FIN | SYN | 100 | B200 | 2026 | 011 | D05 | 10 | POSTED | EUR | 500 |
| L07 | FIN | SYN | 100 | B200 | 2026 | 011 | D06 | 10 | POSTED | EUR | -50 |
| L08 | SALES | SYN | 100 | A100 | 2026 | 011 | S01 | 10 | POSTED | USD | 200 |
| L09 | FIN | SYN | 100 | A100 | 2026 | 011 | D07 | 10 | DRAFT | USD | 900 |
| L10 | FIN | SYN | 100 | A100 | 2026 | 010 | D08 | 10 | POSTED | USD | 90 |

Hợp đồng sản phẩm là FIN, năm 2026/kỳ 011, POSTED, snapshot D1 và phạm vi truy cập A100/B200 đã được duyệt cho người kiểm thử mô phỏng. Kết quả tham chiếu:

| Nhóm | Dòng / khóa dòng | Chứng từ phân biệt | Tổng có dấu | Tổng trị tuyệt đối |
|---|---:|---:|---:|---:|
| A100/USD | 5 / 5 | 4 | 1400 USD | 1600 USD |
| B200/EUR | 2 / 2 | 2 | 450 EUR | 550 EUR |
| Toàn phạm vi | 7 / 7 | 6 | Không cộng USD với EUR | Không cộng USD với EUR |

Đổi quota không làm thay hợp đồng này. Một phương án “tiết kiệm dung lượng” bằng cách bỏ L04 làm số dòng thành 6/chứng từ thành 5, dù tổng tiền không đổi. Bỏ đồng thời một cặp giá trị bù nhau ở dữ liệu khác cũng có thể làm tổng khớp giả. Không chấp nhận đầu ra chỉ vì storage giảm hoặc dashboard mở nhanh hơn.

### 7.2. Những thay đổi phải có phép kiểm riêng

| Phương án được đề xuất | Cửa dữ liệu phải giữ | Điều kiện không được tự suy |
|---|---|---|
| Chỉ tăng quota, không đổi mô hình | Khóa/amount/phạm vi/snapshot không đổi | Không cần đọc lại cấu hình sau Save/Deploy |
| Chuyển lịch F/P sang nối tiếp | Đúng dữ liệu sau từng lượt và tính nhất quán mốc D1 | Chạy chậm hơn có nghĩa dữ liệu vẫn cùng snapshot |
| Bớt một persistence trùng mục đích | Đủ dữ liệu và thời gian đáp ứng của đường tiêu thụ thay thế | View logic thay thế luôn có cùng hiệu năng |
| Thay retention | Chỉ loại phần ngoài hợp đồng và có phê duyệt | Dữ liệu cũ đương nhiên không còn cần đối soát |
| Đổi cách lưu hoặc nơi giữ lịch sử | Khóa, tiền tệ, lineage, quyền và khả năng truy vết còn phù hợp | Nhãn hot/warm/cold tự chứng minh điều kiện đạt |

Không xóa chứng từ mẫu hay sửa số nguồn để làm mức dùng disk xuống dưới quota. Một thay đổi retention ảnh hưởng phạm vi sản phẩm phải được xem là thay hợp đồng, không phải thủ thuật kỹ thuật vô hình.

## 8. Oracle cục bộ cho CAP-03 và cửa dữ liệu

Đoạn JavaScript sau tự chứa. Nó kiểm phép cộng, cửa quota/tenant/runtime mô phỏng và một số lỗi dữ liệu. Nó không đo byte thực, không ước lượng nén, không gọi SAP và không chứng minh cấu hình đã được triển khai.

```javascript
// Chạy bằng Node.js trên chính hằng số của bài; không đọc/ghi file hay gọi mạng.
const eq = (actual, expected, name) => {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(`${name}: ${JSON.stringify(actual)}`);
  }
};
const spaces = [
  { id: "FIN",   disk: 320, used: 240, mem: 80, memUsed: 48 },
  { id: "SALES", disk: 240, used: 180, mem: 60, memUsed: 36 },
  { id: "REF",   disk: 100, used: 60,  mem: 20, memUsed: 12 },
  { id: "LAB",  disk: 60,  used: 20,  mem: 10, memUsed: 4 }
];
const sum = (rows, key) => rows.reduce((a, r) => a + r[key], 0);
eq([sum(spaces,"disk"), sum(spaces,"used"),
    sum(spaces,"mem"), sum(spaces,"memUsed")],
   [720,500,170,100], "S1 totals");
const fin = spaces.find(s => s.id === "FIN");
const stableDisk = fin.used + 28 + 24;
const peakDisk = stableDisk + 50;
const budgetDisk = peakDisk + 20;
const stableMem = fin.memUsed + 4 + 16;
const budgetMem = stableMem + 12;
eq([stableDisk,peakDisk,budgetDisk,stableMem,budgetMem],
   [292,342,362,68,80], "FIN budgets");
eq(peakDisk <= fin.disk, false, "old FIN disk fails peak");
const proposed = { disk: 380, mem: 96 };
eq(proposed.mem <= proposed.disk, true, "allocation shape");
eq([proposed.disk >= budgetDisk, proposed.mem >= budgetMem],
   [true,true], "FIN planned budgets");
eq([720-fin.disk+proposed.disk,170-fin.mem+proposed.mem],
   [780,186], "proposed allocation totals");
const tenant = { used: 660, usable: 850, retained: 72,
                 uncertainty: 30, minHeadroom: 50 };
const checkTenant = overlap => {
  const projected = tenant.used + tenant.retained + overlap + tenant.uncertainty;
  const headroom = tenant.usable - projected;
  return { projected, headroom, pass: headroom >= tenant.minHeadroom };
};
eq(checkTenant(70), { projected: 832, headroom: 18, pass: false }, "schedule A");
eq(checkTenant(30), { projected: 792, headroom: 58, pass: true }, "schedule B");
eq(checkTenant(45), { projected: 807, headroom: 43, pass: false }, "overlap drift");
eq([48+40, Math.max(48,40)], [88,48], "FIN runtime envelopes");
eq([90+48+40+28,90+Math.max(48,40)+28], [206,166], "R1 totals");
eq([88<=80,48<=80], [false,true], "R1 FIN limit");
// id, owner, company, period, document, item, state, currency, amount
const rows = [
  ["L01","FIN","A100","011","D01","10","POSTED","USD",1000],
  ["L02","FIN","A100","011","D01","20","POSTED","USD",200],
  ["L03","FIN","A100","011","D02","10","POSTED","USD",-100],
  ["L04","FIN","A100","011","D03","10","POSTED","USD",0],
  ["L05","FIN","A100","011","D04","10","POSTED","USD",300],
  ["L06","FIN","B200","011","D05","10","POSTED","EUR",500],
  ["L07","FIN","B200","011","D06","10","POSTED","EUR",-50],
  ["L08","SALES","A100","011","S01","10","POSTED","USD",200],
  ["L09","FIN","A100","011","D07","10","DRAFT","USD",900],
  ["L10","FIN","A100","010","D08","10","POSTED","USD",90]
];
// SRC=SYN, CLIENT=100, YEAR=2026, snapshot D1, ledger 0L cố định cho fixture.
const scoped = rows.filter(r => r[1]==="FIN" && r[3]==="011" && r[6]==="POSTED");
const docKey = r => JSON.stringify(["SYN","100",r[2],2026,r[4]]);
const control = rs => ({
  lines: rs.length,
  keys: new Set(rs.map(r=>r[0])).size,
  docs: new Set(rs.map(docKey)).size,
  USD: rs.filter(r=>r[7]==="USD").reduce((a,r)=>a+r[8],0),
  EUR: rs.filter(r=>r[7]==="EUR").reduce((a,r)=>a+r[8],0)
});
eq(control(scoped), {lines:7,keys:7,docs:6,USD:1400,EUR:450}, "D1 baseline");
const noZero = scoped.filter(r=>r[0]!=="L04");
eq(control(noZero), {lines:6,keys:6,docs:5,USD:1400,EUR:450}, "missing zero");
const duplicate = [...scoped,scoped[1]];
eq(control(duplicate), {lines:8,keys:7,docs:6,USD:1600,EUR:450}, "replay line");
const shifted = scoped.map(r=>r.slice());
shifted.find(r=>r[0]==="L01")[8] -= 50;
shifted.find(r=>r[0]==="L02")[8] += 50;
eq(control(shifted), control(scoped), "compensating errors preserve controls");
const expected = new Map(scoped.map(r=>[r[0],r[8]]));
const absDelta = shifted.reduce((a,r)=>a+Math.abs(r[8]-expected.get(r[0])),0);
eq(absDelta,100,"row deltas still reveal error");
console.log("CAP-03 arithmetic and synthetic data controls: PASS");
```

`control()` không phải bộ kiểm dữ liệu tổng quát. Nó dựa vào fixture có đủ trường cố định, currency đã biết và amount hợp lệ. Case bù trừ cuối khối cố ý cho thấy ngay cả số dòng, số khóa, số chứng từ và hai tổng khớp cũng chưa bảo đảm từng số tiền đúng. Khi nghiệm thu đầu ra thật còn cần kiểm giá trị NULL, khóa trùng trước join, currency/thuộc tính theo khóa và phạm vi quyền.

## 9. Sản phẩm mẫu: hồ sơ phân bổ CAP-03 đầu-cuối

### 9.1. Hồ sơ đã điền cho tình huống

| Mục | Nội dung CAP-03 |
|---|---|
| Nhu cầu | Thêm persistence cho sản phẩm FIN, giữ hợp đồng D1 và dự báo 7 ngày |
| Baseline | S1: FIN 240/320 GB disk, 48/80 GB memory storage; tenant physical 660/850 GB |
| Phân bổ đề xuất | FIN disk 380, memory storage 96 GB; tổng quota bốn space 780/186 GB |
| Cửa bị thiếu nếu giữ nguyên | Disk FIN đỉnh 342 > 320; lịch A tenant còn 18 < 50 GB; R1 FIN đồng thời 88 > 80 GB |
| Phương án đủ điều kiện để thử | Quota đề xuất cộng lịch B không chồng F/P; tenant envelope 792, còn 58; R1 FIN envelope 48 |
| Cửa dữ liệu | 7 khóa/6 chứng từ, A100 1400 USD, B200 450 EUR; mọi amount theo khóa và phạm vi D1 phải giữ |
| Giới hạn | Các GB và runtime là giả lập; chưa có xác nhận cấu hình hoặc phép đo SAP thực |
| Trạng thái kết luận | Đủ căn cứ lập đề xuất có điều kiện, chưa đủ nghiệm thu vận hành |
| Chủ thể cần xác nhận | Chủ sản phẩm FIN về dữ liệu; quản trị tài nguyên về tenant/quota; đầu mối lịch nạp về ràng buộc B |

Ba quyết định quan trọng cần bảo vệ bằng bằng chứng:

1. **Tính theo đỉnh thay vì chỉ ổn định.** 292 phù hợp với quota cũ nhưng 342 không phù hợp; đây là lý do thực chất để đề nghị thêm disk.
2. **Giữ hai cửa space và tenant riêng.** Tăng FIN lên 380 không chữa được headroom 18 của lịch A. Lịch B là điều kiện đi cùng chứ không phải ghi chú tùy chọn.
3. **Giữ kiểm dữ liệu sau thay đổi.** L04 bằng 0 vẫn phải tồn tại. Nếu một cách giảm storage làm mất L04 hoặc giữ lặp L02, nó không đạt dù lượng GB đẹp hơn.

### 9.2. Điều gì cần kiểm sau một thay đổi đã được duyệt?

Ở sandbox đã được duyệt, người có quyền phân bổ nhận diện **Space Management → Edit → Space Storage**, kiểm đúng trạng thái **Enable Space Quota**, rồi đối chiếu **Disk** và **Memory** với đề xuất. Phân biệt **Save** với **Deploy** theo tài liệu và quy trình của môi trường. Người chỉ có quyền xem ghi hồ sơ đề xuất, không tự xin quyền rộng hơn hay nhờ đổi cấu hình ngoài phạm vi.

Nếu sau này quản trị viên thực hiện trong một sandbox được phép, bằng chứng nên theo đúng chuỗi sau:

1. Xác nhận đúng tenant/space và hồ sơ thay đổi, tránh nhầm FIN của môi trường khác.
2. Ghi cấu hình trước; phân biệt lưu bản thay đổi với cấu hình có hiệu lực. Đọc lại sau thao tác quản trị, không chỉ dựa thông báo đã bấm nút.
3. Xác nhận lịch B và thứ tự tác vụ được áp dụng trên đúng chu kỳ; không giả rằng người khác đã dời lịch.
4. Thu số đo cùng định nghĩa ở đầu, trong giai đoạn đỉnh và cuối; thiếu metric đỉnh thì giữ cửa đỉnh chờ xác nhận.
5. So dữ liệu đúng mốc D1: tập khóa hai chiều, số lần mỗi khóa, amount/currency và các tổng tách đơn vị.
6. Kiểm đường báo cáo tiêu thụ còn đúng quyền và độ mới; tách kết quả tại nguồn khỏi dữ liệu cache của công cụ.
7. Ghi ngoại lệ, ngưỡng nội bộ và thời điểm kiểm lại. Nếu growth thực tế khác 4 GB/ngày, tính lại chứ không tiếp tục dùng mốc bốn ngày như một cam kết.

Bài học không thực hiện chuỗi đó trên hệ thống thật. Dòng “Đủ điều kiện thử” không được sửa thành “Đã triển khai và chạy tốt” khi mới chỉ kiểm JavaScript.

### 9.3. Khi phát hiện khóa space hoặc nguy cơ đầy tenant

SAP mô tả cơ chế khóa liên quan vượt storage quota và nguy cơ disk tenant; cần xác định nguyên nhân và quy trình quản trị đúng phiên bản. Xem [Manage Tenant Disk Storage](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/27d4c686dc9f49c5bd70d826232ee814.html) và [Unlock a Locked Space](https://help.sap.com/docs/r/be5967d099974c69b77f4549425ca4c0/cloud/en-US/c05b6a6d06db427dbdd3041d61fd5840.html).

Trong phạm vi học tập, cách xử lý là giữ bằng chứng tối thiểu, báo đúng đầu mối và dừng đề xuất chạy thêm workload chưa được duyệt. Không bật/tắt quota, mở khóa lặp lại, xóa audit log, xóa space hoặc bỏ kiểm dữ liệu để chạy cho qua. Việc xóa dữ liệu có thể ảnh hưởng lưu giữ, đối soát và khả năng phục hồi, cần được phê duyệt riêng.

Nếu không biết space bị khóa thủ công, do quota hay do tình trạng tenant, ghi rõ chưa xác định. Một thông báo giống nhau trên nhiều space không đủ để kết luận tất cả cùng hết quota riêng. Tách nguyên nhân quan sát khỏi giả thuyết.

### 9.4. Gói đầu ra và tiêu chí chấp nhận

Sản phẩm hoàn chỉnh của CAP-03 gồm bảng phân bổ 380/96 GB và tổng quota 780/186 ở mục 5, mô hình timeline R1 ở mục 6, cửa chứng từ D1 ở mục 7, oracle tự chứa ở mục 8 và hồ sơ kết luận đã điền ở mục 9.1. Các phần này dùng chung baseline/giả định nhưng có mục đích khác nhau: oracle chứng minh số học trên fixture; hồ sơ mới chỉ đề xuất phương án cần người có quyền xác nhận. Không biến việc đã tính được 58 GB thành nhật ký tenant thực sự còn 58 GB.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| S1, kỳ 7 ngày và phân bổ FIN đề xuất 380/96 GB | Tính stable, đỉnh, dự phòng rồi so từng loại quota | Disk budget 362, memory storage budget 80; còn 18/16 sau dự phòng; tổng quota bốn space là 780/186. Chỉ đạt cửa thiết kế storage của fixture |
| Các giả định tenant và R1 giữ nguyên, lịch B thật sự không chồng F/P và giải phóng đúng phần tạm | Tính đỉnh tenant và envelope xử lý riêng | Tenant projected 792/headroom 58, qua chính sách 50; FIN runtime envelope 48 so với 80. Ghi đủ điều kiện lập đề xuất, runtime thật vẫn chưa xác minh |
| Chỉ đổi overlap tenant thành 45 GB, hoặc riêng growth FIN thành 6 GB/ngày | Chạy lại phép kiểm cùng đơn vị, không cộng dồn hai biến thể | Hai ca độc lập cho headroom 43 hoặc 44, đều chưa đạt 50. Chặn kết luận lịch B cũ; không tăng quota FIN để che cửa tenant |
| Bản sau thay đổi phải giữ D1, hoặc thiếu metric peak P | So hai chiều bảy khóa/amount/currency, kiểm dữ liệu cùng trạng thái bằng chứng | D1 đủ 7 dòng/6 chứng từ/1400 USD/450 EUR và từng amount đúng; thiếu L04 hay abs delta 100 đều bị từ chối. Thiếu peak P giữ UNKNOWN và chưa nghiệm thu runtime dù cửa dữ liệu đạt |

**Nhánh ngoại lệ:** nếu baseline khác thời điểm hoặc không giải thích được khoản overlap đã nằm trong Used hay chưa, dừng phép cộng và lấy lại định nghĩa được phép trước khi chốt số. Nếu FIN/tenant qua cửa tính toán nhưng metric P còn thiếu, chủ lịch nạp và quản trị tài nguyên nhận phần cần xác nhận; chủ sản phẩm vẫn kiểm D1 độc lập. Không tự mở khóa, sửa retention hoặc xóa log để hoàn tất một hồ sơ đang thiếu bằng chứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả trong CAP-03 | Cách sửa cụ thể |
|---|---|---|
| Dùng 80 GB trống của FIN để chấp nhận lượt nạp | Chỉ nhìn quota trừ Used, bỏ growth/persistence/overlap; đỉnh cần thêm 102 GB so với baseline 240 | Tính 28 + 24 + 50 trước, rồi thêm dự phòng 20; so budget 362 với quota thay vì chỉ so 292 |
| Lấy tổng quota 780 làm disk Used tenant | Quota là giới hạn phân bổ, không phải lượng vật lý; thay số này làm sai baseline dự báo | Giữ physical Used 660 và công thức tenant riêng; dùng 780 chỉ đối chiếu bảng cấu hình |
| Cộng 72 + 52 khi tính retained tenant | FIN 52 đã nằm trong tổng 72; cộng lại đếm hai lần cùng phần tăng | Ghi quan hệ bao hàm; lịch B dùng 660 + 72 + 30 + 30 = 792, không thêm 52 |
| Cộng overlap tenant 70 với FIN 50 | 70 đã bao gồm 50; cộng chồng làm sai đỉnh chung và đề nghị tài nguyên | Dùng timeline/định nghĩa peak đồng thời; tách lịch A/B và giữ khoản 50 trong ngân sách FIN riêng |
| Trừ 15% một lần nữa khỏi Usable 850 | Fixture đã cho Usable sau phần dự phòng tương ứng; phép trừ lần hai làm mất dung lượng so sánh hợp lệ | So 832/792 với 850 đúng hợp đồng; chính sách còn 50 GB là cửa riêng, không sửa Usable |
| Tăng memory storage để chữa mọi OOM | Runtime FIN A là 88 so với limit 80, khác footprint 68; đổi storage quota chưa chứng minh xử lý đạt | Kiểm workload, metric và lịch riêng; R1 lịch B cho envelope 48, còn runtime thật phải xác nhận |
| Coi một ô peak trống là 0 | Loại tác vụ hoặc điều kiện ghi nhận có thể thiếu; dùng 0 khiến dự báo đỉnh thấp giả | Giữ UNKNOWN, ghi metric còn thiếu và yêu cầu bằng chứng tối thiểu được phép; chưa ghi runtime PASS |
| Bỏ quota để tránh cảnh báo | Tắt hạn mức không tạo thêm tài nguyên tenant; có thể làm space cạnh tranh với workload khác | Giữ kiểm soát tiêu thụ đã duyệt, phân loại đúng nguyên nhân và chuyển đề xuất tài nguyên/lịch cho quản trị viên |
| Xóa dòng 0 hoặc bỏ lịch sử tùy ý | Vi phạm hợp đồng dữ liệu và lưu giữ dù tổng tiền có thể vẫn khớp | Kiểm khóa và retention trước thay đổi; D1 phải giữ L04 và đủ sáu chứng từ; mọi đổi phạm vi cần chủ dữ liệu duyệt |
| Chỉ đọc ảnh sau thành công | Ảnh cuối không thấy đỉnh trung gian; 292 không đại diện đỉnh 342 | Thu timeline đúng phạm vi qua đầu mối được phép hoặc ghi thiếu bằng chứng; không gán số dự báo thành số đã đo |
| Gọi 4 GB/ngày là định luật tăng trưởng | Giả định chỉ có hiệu lực trong chân trời case; growth 6 làm tenant headroom còn 44 | Theo dõi chênh so dự báo và tính lại cả space lẫn tenant khi growth/retention hoặc persistence đổi |
| Ghi PASS vận hành từ oracle cục bộ | Oracle không đọc tenant, deploy cấu hình hay chạy workload, nên kết luận vượt bằng chứng | Tách tính số, triển khai và quan sát runtime; giữ hồ sơ ở mức đề xuất có điều kiện đến khi từng cửa có xác nhận |

## Bài thực hành

Mỗi bài bắt đầu từ dữ kiện gốc CAP-03 trừ khi đề nói khác. Không cộng dồn các biến thể.

### Bài 1. Số ổn định che đỉnh

Một người đề nghị giữ disk FIN ở 320 GB vì dự báo cuối kỳ chỉ 292 GB. Hãy tính nhu cầu đỉnh, ngân sách gồm dự phòng và phần thiếu của quota cũ. Viết kết luận không quá ba câu, không đề xuất xóa dữ liệu.

<details>
<summary>Tự đối chiếu Bài 1</summary>

Đỉnh là 292 + 50 = 342 GB, thiếu 22 GB so với quota 320. Nếu tính dự phòng thiết kế 20 GB thì ngân sách là 362, thiếu 42 GB. Kết luận: quota cũ có thể chứa trạng thái ổn định nhưng chưa đủ bao phủ kế hoạch đỉnh; cần phương án tài nguyên hoặc lịch/thiết kế được duyệt, kèm kiểm tenant và dữ liệu, không chỉ nhìn số sau nạp.

</details>

### Bài 2. Tổng quota đúng nhưng headroom sai

Giữ đề xuất FIN 380/96 và mọi dữ kiện gốc. Người quản trị lịch đề xuất overlap tenant 45 GB thay vì 30. Hãy tính headroom, kết luận theo chính sách 50 GB và xác định overlap tối đa mà mô hình này cho phép.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Peak có dự trù = 660 + 72 + 45 + 30 = 807 GB; headroom = 850 − 807 = 43 GB, không đạt. Điều kiện `850 − (660 + 72 + overlap + 30) ≥ 50` cho `overlap ≤ 38 GB`. 38 chỉ là nghiệm của mô hình đã cho, không phải giới hạn SAP; ở biên đúng 50 không có phần dư thêm so với chính sách. Nếu một thành phần dự báo còn chưa xác nhận, không dùng phép tính này làm phê duyệt chắc chắn.

</details>

### Bài 3. Phân biệt storage với runtime

FIN có memory storage cuối kỳ 68 GB và quota đề xuất 96 GB. Hai tác vụ F/P cùng chạy có peak bổ sung 48/40 GB và giới hạn tổng FIN giả lập 80 GB. Một người nói “96 − 68 = 28 GB đủ để chạy P”. Hãy bác bỏ hoặc chấp nhận bằng đúng ngữ nghĩa và tính cửa FIN cho lịch A/B.

<details>
<summary>Tự đối chiếu Bài 3</summary>

Bác bỏ. 28 là khoảng chênh của chỉ tiêu storage, không phải ngân sách runtime cho P. Với R1, FIN lịch A là 48 + 40 = 88 > 80 nên không đạt cửa giả lập; lịch B không chồng hai tác vụ nên envelope là 48 ≤ 80. Điều này chỉ chứng minh logic của mô hình, còn runtime thật phụ thuộc số đo, giới hạn có hiệu lực và workload khác.

</details>

### Bài 4. Tăng trưởng thay đổi

Chỉ trong bài này, FIN tăng ròng 6 GB/ngày trong bảy ngày, các khoản persistence 24, overlap 50 và dự phòng disk 20 giữ nguyên. Tính ngân sách space, phần còn so với quota đề xuất 380. Với tenant, giả sử 72 GB retained gốc tăng thêm đúng phần FIN tăng vượt dự báo, lịch B giữ overlap 30; tính lại cửa 50 GB.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Tăng ròng mới 42 thay 28, thêm 14 GB. FIN stable = 240 + 42 + 24 = 306; peak = 356; ngân sách = 376, quota 380 còn 4 GB sau dự phòng. Tenant retained = 72 + 14 = 86; projected = 660 + 86 + 30 + 30 = 806; headroom = 44 < 50, không đạt. Dù space còn qua ngân sách, cửa tenant đã thất bại; phải tính lại kế hoạch trước khi chạy, không giữ kết luận B cũ.

</details>

### Bài 5. Dung lượng nhỏ hơn nhưng dữ liệu sai

Từ bảy dòng hợp lệ D1, bản sau thay đổi mất L04. Một biến thể độc lập khác vẫn đủ bảy khóa nhưng L01 giảm 50 USD và L02 tăng 50 USD. Hãy nêu bộ đếm/tổng nào phát hiện và bộ nào không phát hiện từng lỗi.

<details>
<summary>Tự đối chiếu Bài 5</summary>

Mất L04: còn 6 dòng/6 khóa/5 chứng từ; USD vẫn 1400 và EUR vẫn 450. Phép so tập khóa phát hiện thiếu L04, số dòng và số chứng từ cũng thay đổi; chỉ so tổng tiền sẽ lọt.

Biến thể bù trừ: vẫn 7 dòng/7 khóa/6 chứng từ và hai tổng không đổi; ngay cả tổng trị tuyệt đối USD vẫn 1600 vì L01/L02 vẫn dương. So amount theo khóa cho delta −50 và +50, tổng trị tuyệt đối delta 100 USD. Không nhận bản mới chỉ từ tổng và bộ đếm khớp.

</details>

### Bài 6. Thiếu metric và đề xuất quá phạm vi

Task log không có giá trị peak cho P. Một người đề nghị ghi 0 rồi tăng quota memory storage để “dự phòng”, sau đó tự mở khóa space và xóa log nếu đầy. Hãy viết nội dung phiếu phản hồi gồm điều đã biết, điều chưa biết, hành động được phép và việc không được làm trong bài.

<details>
<summary>Tự đối chiếu Bài 6</summary>

Đã biết: có trạng thái/định danh lượt chạy và metric peak chưa được cung cấp. Chưa biết: peak xử lý P, lý do metric thiếu, loại khóa hoặc nguyên nhân đầy nếu thực sự có. Giữ UNKNOWN, đối chiếu loại tác vụ/điều kiện ghi nhận với tài liệu và yêu cầu đầu mối có quyền cung cấp bằng chứng tối thiểu; chưa nghiệm thu cửa runtime.

Không coi ô trống là 0, không dùng quota memory storage thay peak, không tự bật cấu hình tracing, mở khóa hoặc xóa log. Tăng quota, thay giới hạn xử lý và dọn dữ liệu là các quyết định khác nhau, phải được quản trị viên và chủ dữ liệu xem xét theo phạm vi được duyệt.

</details>

## 10. Ma trận kiểm thử trước khi bàn giao hồ sơ

| Ca | Điều được thay đổi riêng | Kỳ vọng kiểm chứng được |
|---|---|---|
| C01 | Baseline gốc | Tổng quota disk/memory 720/170, used theo space 500/100 |
| C02 | Chỉ tính cuối kỳ FIN | Stable disk/memory storage 292/68 |
| C03 | Thêm đỉnh và dự phòng FIN | Ngân sách 362/80; disk quota cũ không đủ |
| C04 | Áp đề xuất 380/96 trong bảng tính | Tổng quota 780/186; không gắn nhãn đã deploy |
| C05 | Lịch tenant A | Projected 832, headroom 18, chưa đạt chính sách |
| C06 | Lịch tenant B | Projected 792, headroom 58, đạt phép tính giả lập |
| C07 | Overlap tenant 45 | Headroom 43, không đạt; không sửa quota FIN để che cửa tenant |
| C08 | Tăng trưởng FIN 6 thay 4 GB/ngày | Space budget 376; tenant headroom 44, phải tính lại kế hoạch |
| C09 | Runtime FIN A/B | Envelope 88/48 đối với limit 80; storage quota không thay kết luận |
| C10 | Thiếu metric peak | UNKNOWN, không đổi thành 0 hoặc runtime PASS |
| C11 | Bản D1 thiếu L04 | Từ chối dù hai tổng tiền khớp |
| C12 | Bản D1 lặp L02 | 8 dòng/7 khóa, USD 1600; kiểm trùng trước đối chiếu |
| C13 | D1 hai delta bù trừ | Tổng và bộ đếm khớp, abs delta theo khóa 100, từ chối |
| C14 | Nhầm GB/GiB hoặc thời điểm | Dừng cộng cho tới khi chuẩn hóa và xác nhận phạm vi |
| C15 | Số đo ngoài quyền xem | Ghi thiếu bằng chứng và chuyển đúng đầu mối, không mở rộng truy cập |

Bảng này là bộ kiểm của hồ sơ CAP-03, không phải tập ca đã chạy trên SAP. Tại thời điểm làm bài chỉ có phép tính và oracle cục bộ được xác minh; cấu hình, runtime và số liệu sau một thay đổi thật đều chưa có.

## Câu hỏi tự kiểm tra

1. Vì sao memory storage used và processing memory peak không thể thay nhau dù cùng ghi đơn vị GB?
2. Một space đã được tăng quota và Deploy có tự chứng minh tenant có đủ disk vật lý không?
3. Vì sao hai tổng disk used của space và filesystem tenant khác nhau chưa chứng minh bị rò rỉ dữ liệu?
4. Nếu tác vụ F/P bắt đầu lệch giờ nhưng bản tạm F còn tồn tại khi P dựng bản mới, điều gì xảy ra với giả định overlap lịch B?
5. Khi quota memory storage bằng đúng ngân sách thiết kế, có được kết luận luôn nằm dưới ngưỡng cảnh báo không?
6. Tại sao số dòng, số chứng từ và tổng tiền đều khớp vẫn chưa đủ nghiệm thu D1?
7. Có thể lấy mức tăng GB chia cho số dòng D1 để sizing tenant sản xuất hoặc coi ô peak không có số là không dùng memory không?

<details>
<summary>Gợi ý trả lời tự kiểm tra 1–7</summary>

1. **Chúng đo hai đối tượng khác nhau.** Storage là nhu cầu lưu dữ liệu theo metric đã chọn, còn peak xử lý thuộc một lượt/timeline và giới hạn thực thi. Phép trừ quota storage với used không tạo ngân sách cho một statement.
2. **Không.** Deploy chỉ là một phần bằng chứng cấu hình hiệu lực; quota không tạo disk tenant. CAP-03 vẫn phải so physical projected với Usable và chính sách headroom riêng, rồi kiểm peak/runtime thực nếu muốn nghiệm thu vận hành.
3. **Hai phạm vi có thể không cùng cơ sở.** Filesystem có cấu trúc volume và các phần dữ liệu khác, trong khi tổng space phụ thuộc bộ lọc/chỉ tiêu. Phải đọc định nghĩa, thời điểm và bảng phân rã; chênh 160 GB của fixture chưa có nguyên nhân cụ thể được chứng minh.
4. **Giả định đỉnh 30 không còn được bảo đảm.** Điều quyết định là cùng tồn tại và thời điểm giải phóng, không chỉ giờ bắt đầu. Cần dựng lại timeline và phép tính, giữ phần chưa biết; không tiếp tục dùng headroom 58 như kết quả đã chắc chắn.
5. **Không.** Đủ ngân sách và tỷ lệ cảnh báo là hai cửa khác nhau. Quota cũ 80 bằng budget memory storage 80, nhưng stable 68/80 = 85% đã vượt mốc xem xét 80% của nhóm; mốc này cũng không phải lệnh dừng mặc định SAP.
6. **Các lỗi có thể bù nhau theo khóa.** Giảm L01 50 và tăng L02 50 giữ mọi bộ đếm cùng tổng, cả tổng trị tuyệt đối tiền vẫn khớp. So từng amount/currency/thuộc tính theo khóa sau kiểm thiếu, thừa và trùng mới phát hiện abs delta 100 USD.
7. **Không cho cả hai.** Fixture nhỏ dùng kiểm logic, không đo nén, chỉ mục, lịch sử hay workload đại diện để suy byte/dòng sản xuất. Ô peak trống phải giữ UNKNOWN theo điều kiện công cụ; hai suy luận đó đều biến thiếu bằng chứng thành một số chính xác giả.

</details>

## Checklist nghiệm thu hồ sơ dung lượng

- [ ] Hồ sơ ghi đúng tenant, HANA database space và quyền xem; không áp quota disk/memory này nguyên xi cho file space.
- [ ] CAPTURE_ID, timezone, metric/card, đơn vị GB/GiB và phạm vi Used/Usable/Total đã được xác nhận cho từng số.
- [ ] Quota lưu, cấu hình có hiệu lực, lượng đã dùng và processing peak có cột riêng; không dùng một số memory thay số khác.
- [ ] Baseline bốn space khớp allocated 720/170 và used 500/100; physical tenant 660 được giữ độc lập.
- [ ] Growth 28, persistence 24, overlap FIN 50 và reserve 20 được đánh dấu thêm/bao hàm; FIN budget 362/80 tính không trùng.
- [ ] Đề xuất 380/96 giữ memory allocation không lớn hơn disk; tổng quota mới 780/186 không bị gọi là physical Used.
- [ ] Tenant lịch A/B lần lượt projected 832/792 và headroom 18/58 so với Usable 850; không trừ 15% hay uncertainty hai lần.
- [ ] Lịch B có bằng chứng điều kiện không chồng F/P và giải phóng phần tạm; drift overlap/growth làm thất bại phải tính lại cả hai cấp.
- [ ] Cửa R1 phân biệt envelope FIN 88/48 với limit 80 và tổng runtime 206/166; metric thiếu giữ UNKNOWN, không suy runtime PASS từ 256.
- [ ] D1 giữ bảy khóa/sáu chứng từ, 1400 USD/450 EUR, L04 bằng 0, dấu âm và amount/currency từng khóa; không chỉ so net.
- [ ] Ma trận có ca thiếu L04, replay L02, bù trừ amount, sai đơn vị/thời điểm và metric chưa được phép xem với kết luận riêng.
- [ ] Hồ sơ tách số giả lập, đề xuất, cấu hình đã xác nhận và runtime chưa chạy; có chủ phê duyệt/ngoại lệ, không tự xóa log, mở khóa hoặc mở rộng quyền.

## 11. Ghi nhớ khi đọc một yêu cầu tăng quota

Hãy đọc đề nghị theo chuỗi: **đúng loại tài nguyên → đúng số đo → đủ đỉnh và tăng trưởng → qua cả space lẫn tenant → giữ đúng dữ liệu → có người xác nhận**.

CAP-03 cho thấy ba việc có thể đồng thời đúng: FIN cần thêm disk, tổng quota mới trông phù hợp, nhưng lịch chạy cũ vẫn không đạt cửa tenant và runtime giả lập. Cách giải quyết không phải tắt quota hoặc xóa dữ liệu cho sạch; đó là một đề xuất có điều kiện, đủ số kiểm soát và nói rõ bằng chứng nào còn thiếu.

Đừng nhầm việc tính đúng với việc đã thay đổi đúng. Một bảng dự báo đẹp là đầu vào cho quản trị tài nguyên; nó chưa thay thế kiểm tra sau triển khai, đối soát chứng từ và xác nhận phạm vi người xem báo cáo.

## Tài liệu tham khảo

Các nguồn sau là tài liệu SAP chính thức được tra cứu cho hành vi sản phẩm. CAP-03, R1, D1, số GB, ngưỡng cảnh báo 80%, chính sách 50 GB và các phép kiểm là thiết kế học tập của bài, không phải thông số hoặc chứng nhận của SAP. Trang Help tương tác có thể không hiện văn bản trực tiếp; các bản Markdown trên **SAP-docs** là nguồn chính thức dùng để đối chiếu nội dung tương ứng. Khi áp dụng, chọn đúng phiên bản và loại space của tenant.

1. [SAP Help — Allocate Storage to a Space](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/f414c3d62bfe49b38e2cfdd7b4e7d786.html): phân bổ storage quota và giới hạn phạm vi thuộc tính. [Bản SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Creating-Spaces-and-Allocating-Storage/allocate-storage-to-a-space-f414c3d.md).
2. [SAP Help — Creating Spaces and Allocating Resources](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/2ace657356d54199b0b87d2327b1a70b.html): phân biệt các loại space và tài nguyên liên quan.
3. [SAP-docs — Monitoring System Disk, Memory, and Performance](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/monitoring-system-disk-memory-and-performance-bce718d.md): xác định đúng chỉ tiêu tenant, space, storage và processing.
4. [SAP Help — Monitor Your Space Storage Consumption](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/94fe6c13f6a340288cd50ee355566591.html): cách quan sát storage theo space và đối tượng.
5. [SAP-docs — Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md): trạng thái lượt chạy, ngữ cảnh và điều kiện xuất hiện thông tin peak memory.
6. [SAP-docs — Set Priorities and Statement Limits for Spaces or Groups](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Creating-Spaces-and-Allocating-Storage/set-priorities-and-statement-limits-for-spaces-or-groups-d66ac1e.md): phân biệt điều khiển workload với quota lưu trữ.
7. [SAP-docs — Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md): bộ nhớ trung gian và mức đồng thời khi persist.
8. [SAP Help — Manage Tenant Disk Storage](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/27d4c686dc9f49c5bd70d826232ee814.html): trách nhiệm quản lý nguy cơ đầy disk tenant.
9. [SAP Help — Unlock a Locked Space](https://help.sap.com/docs/r/be5967d099974c69b77f4549425ca4c0/cloud/en-US/c05b6a6d06db427dbdd3041d61fd5840.html): phân tích trạng thái khóa theo đúng điều kiện và quyền quản trị; bài này không thực hiện mở khóa.
