# Khoanh vùng đối tượng lỗi trong một luồng nhiều bảng

> **Trọng tâm bài học:** Một luồng có năm bảng nạp thành công và một bảng lỗi chưa tạo thành bộ dữ liệu sẵn sàng cho báo cáo; một bảng hoàn tất vẫn có thể thuộc sai kỳ dữ liệu.
> **Nguyên tắc cốt lõi:** Khoanh vùng riêng lỗi vận hành, sai hợp đồng dữ liệu và ảnh hưởng xuống sản phẩm; chỉ đề nghị phục hồi sau khi gắn bằng chứng với đúng run, object và mốc đối chiếu.

## Mục tiêu học tập

- Đi từ một cảnh báo cấp luồng đến đúng lần chạy, đối tượng và phần bằng chứng liên quan, không gộp lịch sử của nhiều lần chạy.
- Phân biệt lỗi nạp một phần với dữ liệu tham chiếu cũ, thiếu khóa liên kết hoặc lệch phạm vi đối chiếu.
- Lập bảng kiểm soát theo từng đối tượng: phiên bản nguồn, số dòng, tập khóa và số tiền theo tiền tệ.
- Chỉ ra ảnh hưởng của bảng giao dịch và bảng tham chiếu lên báo cáo; chọn phạm vi phục hồi nhỏ nhất có căn cứ.
- Viết kết luận có bằng chứng, giới hạn và điều kiện mở lại cổng sử dụng dữ liệu.

**Bối cảnh và phạm vi.** Đây là bài thuộc chương **Luồng nạp Datasphere**, trong phạm vi SAP Data Analytics: theo vết dữ liệu từ chứng từ nguồn đến mô hình báo cáo. Bài không hướng dẫn khắc phục mọi lỗi kết nối hoặc tối ưu hiệu năng. Trọng tâm là một replication flow nạp nhiều bảng vào **local table quan hệ trong standard space**; không dùng file space, inbound buffer hoặc thao tác merge file.

Các tên bảng, chứng từ, lần chạy, log, phiên bản và số liệu bên dưới đều là **dữ liệu học tập tổng hợp**. Chúng không phải bảng chuẩn SAP, tên CDS được SAP phát hành, mã lỗi sản phẩm hay trích xuất từ tenant thật. Phần thực hành chỉ đọc các cấu trúc trong bộ nhớ; không cần tài khoản, không truy cập mạng, không khởi chạy SAP và không sửa dữ liệu nguồn/đích.

## 1. Đừng để trạng thái cấp luồng che khuất từng đối tượng

### 1.1. Ba câu hỏi khác nhau

| Câu hỏi | Đơn vị phải nhìn | Bằng chứng phù hợp |
|---|---|---|
| Lần chạy nào đang có vấn đề? | Space, flow và run cụ thể | Mã run, thời điểm quan sát, loại nạp, trạng thái và thông điệp tương ứng |
| Bảng nào nạp lỗi hoặc chưa xong? | Replication object trong run đó | Trạng thái đối tượng, thông điệp và chi tiết phần nạp liên quan |
| Dữ liệu đã dùng được cho báo cáo chưa? | Bộ bảng mà sản phẩm dữ liệu phụ thuộc | Mốc dữ liệu theo bảng, khóa, số tiền, liên kết và điều kiện chấp nhận |

Câu trả lời ở hàng đầu không thay thế hai hàng sau. Một thông báo timeout khoanh vùng một bước thất bại, chưa tự chứng minh mất bao nhiêu dòng. Một bộ đếm truyền dữ liệu cũng chưa chứng minh không mất khóa hoặc không sai tiền.

Theo SAP, màn hình giám sát thể hiện trạng thái tổng hợp và có thể bổ sung trạng thái của đối tượng trong ngoặc. Với nạp ban đầu, luồng có thể vẫn chạy trong khi một số đối tượng lỗi; với luồng delta, trạng thái hoạt động cũng có thể đi kèm đối tượng lỗi. Khi luồng còn chạy hoặc hoạt động, không thể mở một run khác cho cùng luồng. Vì vậy phải đọc xuống cấp đối tượng thay vì suy luận từ một nhãn tổng hợp. [SAP: Statuses and Substatuses for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/statuses-and-substatuses-for-replication-flows-fafc1e2.md)

### 1.2. Thành công kỹ thuật không phải cam kết nhất quán liên bảng

Trong bài, “hoàn tất nạp” chỉ trả lời rằng bước nạp được báo thành công với đầu vào thực sự đã dùng. Nếu đầu vào là ảnh khách hàng của kỳ trước, hoàn tất việc nạp ảnh cũ không biến nó thành ảnh mới.

Đừng tự đặt các giả định sau:

- Các đối tượng trong cùng flow bắt đầu cùng lúc hoặc đọc cùng một snapshot giao dịch xuyên bảng.
- Bảng có thời điểm kết thúc muộn nhất luôn là bảng mới nhất về nghiệp vụ.
- Một bảng có đủ số dòng thì có đúng tập khóa.
- Hai bảng cùng có phiên bản tên “17” nghĩa là hai phiên bản đó tương thích.
- Dữ liệu đã xuất hiện ở đích là toàn bộ phần đã được hệ thống xác nhận bền vững.

Cần một **manifest đối chiếu** do bài thực hành định nghĩa: bảng nào, phạm vi nào, phiên bản nguồn nào và mốc nghiệp vụ nào được chấp nhận. Manifest này là hợp đồng học tập, không phải một tính năng snapshot xuyên bảng mặc định của Datasphere.

### 1.3. Điều được xem và điều không được tự làm

Trong môi trường thật, chỉ người có quyền thích hợp mới được xem chi tiết giám sát hoặc dữ liệu nghiệp vụ. Quyền đọc log không đồng nghĩa với quyền chạy lại hay thay đổi flow. Nếu không có quyền, ghi rõ điểm bị chặn và yêu cầu chủ sở hữu cung cấp bằng chứng đã lược bỏ dữ liệu nhạy cảm; không dùng tài khoản khác hoặc tìm đường vòng.

Bài này chỉ xây dựng **đề xuất xử lý**, không thực hiện pause, stop, restart, deploy, thay nguồn, sửa quyền hoặc công bố báo cáo. Một ảnh chụp màn hình có nút thao tác không phải là phê duyệt sử dụng nút đó.

## 2. Tình huống: báo cáo doanh thu có một bảng lỗi và một bảng cũ

### 2.1. Hợp đồng của lần đối chiếu

Nhóm phân tích cần xác nhận bộ dữ liệu cho báo cáo `SALES_CERTIFIED_C17` trước khi cho người dùng xem kỳ mới. Bộ nguồn là dữ liệu tổng hợp được đóng băng riêng theo từng bảng.

| Thuộc tính | Giá trị của tình huống |
|---|---|
| Space / flow | `TRAIN_SD` / `RF_SD_COHORT` |
| Run đang điều tra | `RUN_C17_01` |
| Loại nạp | Tất cả sáu đối tượng là `Initial Only` |
| Cohort nghiệp vụ yêu cầu | `C17` |
| Mốc nghiệp vụ | `2026-12-16T08:00:00Z`, UTC |
| Thời điểm chụp đích để đối chiếu | `2026-12-16T08:06:00Z`, UTC |
| Client và phạm vi | Client `100`, company `1000` và `2000`, năm `2026` |
| Quy tắc tiền | Giá trị nguyên theo đơn vị tiền tệ ghi trên dòng, không có số lẻ trong fixture |
| Cổng sử dụng | Chưa cho phép thay phiên bản báo cáo được chứng nhận; giữ phiên bản cũ đã được duyệt |

`C17` chỉ là nhãn bộ dữ liệu do nhóm học tập quy ước. Mỗi bảng có một mã ảnh riêng. Việc quy chúng về cùng cohort phải dựa trên manifest đã được xác nhận, không dựa vào việc mã ảnh trông giống nhau.

| Mã | Đối tượng / bảng đích tổng hợp | Vai trò | Ảnh nguồn yêu cầu trong C17 | Khóa trong bài | Số dòng nguồn |
|---|---|---|---|---|---:|
| H | `OBJ_H` / `T_BILL_HEADER` | Đầu chứng từ | `H17` | client, company, year, doc | 5 |
| I | `OBJ_I` / `T_BILL_ITEM` | Dòng doanh thu, bảng fact | `I17` | client, company, year, doc, item | 8 |
| C | `OBJ_C` / `T_CUSTOMER` | Tham chiếu khách hàng | `C17_REF` | client, customer | 5 |
| P | `OBJ_P` / `T_PRODUCT` | Tham chiếu sản phẩm | `P17` | client, product | 4 |
| X | `OBJ_X` / `T_FX` | Tỷ giá minh họa | `X17` | rateDate, from, to | 2 |
| O | `OBJ_O` / `T_COMPANY` | Tham chiếu đơn vị | `O17` | client, company | 2 |

Đầu chứng từ H và dòng I là hai cấp hạt khác nhau. Không so sánh “H có 5, I có 8” như một sai lệch. Cũng không lấy tổng 26 dòng của sáu bảng làm thước đo chất lượng; mỗi dòng ở mỗi bảng mang ý nghĩa khác nhau.

### 2.2. Đầu chứng từ nguồn H17

Các mã B01–B05 là mã chứng từ giả lập, không phải số chứng từ thật. Tất cả thuộc client `100`, năm `2026`.

| Company | Doc | Customer | Currency |
|---|---|---|---|
| 1000 | B01 | C01 | VND |
| 1000 | B02 | C02 | VND |
| 2000 | B03 | C03 | USD |
| 2000 | B04 | C04 | USD |
| 1000 | B05 | C05 | VND |

### 2.3. Dòng doanh thu nguồn I17 và ảnh đích quan sát

Tất cả các dòng cũng thuộc client `100`, năm `2026`. `Amount` là doanh thu giả lập đã chuẩn hóa dấu; không mô phỏng toàn bộ quy tắc hạch toán, thuế hoặc hủy chứng từ SAP.

| Company | Doc | Item | Product | Currency | Amount | Có ở đích lúc 08:06? |
|---|---|---|---|---|---:|---|
| 1000 | B01 | 10 | P10 | VND | 1.000.000 | Có |
| 1000 | B01 | 20 | P20 | VND | 500.000 | Có |
| 1000 | B02 | 10 | P20 | VND | 700.000 | Có |
| 1000 | B02 | 20 | P30 | VND | 300.000 | Không |
| 2000 | B03 | 10 | P10 | USD | 100 | Có |
| 2000 | B03 | 20 | P30 | USD | 50 | Có |
| 2000 | B04 | 10 | P40 | USD | 150 | Không |
| 1000 | B05 | 10 | P40 | VND | 2.000.000 | Có |

Số tiền trong bảng dùng dấu chấm tách hàng nghìn. Trong mã JavaScript dùng số nguyên không có dấu tách, ví dụ `1000000`. Không diễn giải `1.000.000` là số thập phân.

### 2.4. Bảng tham chiếu: lỗi kín nằm ở khách hàng

| Bảng | Dữ liệu nguồn yêu cầu | Dữ liệu đích quan sát |
|---|---|---|
| C | C01=Retail, C02=Retail, C03=Wholesale, C04=Wholesale, C05=Retail | Chỉ C01–C04, giá trị không đổi; thiếu C05 |
| P | P10=A, P20=A, P30=B, P40=B | Đủ bốn sản phẩm và đúng nhóm |
| X | Ngày 2026-12-16: VND→VND=1; USD→VND=25.000 | Đủ hai dòng và đúng tỷ giá |
| O | Company 1000=VN; company 2000=US | Đủ hai dòng và đúng thuộc tính |

Bản chụp cấu hình tổng hợp cho biết `OBJ_C` thực sự đọc ảnh `C16_REF`, thuộc cohort `C16`, đóng băng lúc 07:00. Ảnh này có bốn khách hàng. Khách hàng C05 xuất hiện trong ảnh `C17_REF` theo hợp đồng, nhưng chưa có trong `C16_REF`. Vì vậy nạp được bốn khách hàng từ ảnh cũ **không phải lỗi vận chuyển được chứng minh**, mà là không đạt yêu cầu đầu vào của bộ C17.

Không kết luận rằng khách hàng mới luôn có thể được bổ sung bằng cách chạy lại cùng nguồn. Nếu vẫn đọc `C16_REF`, chạy lại thành công cũng vẫn chỉ có bốn khách hàng.

## 3. Đọc bằng chứng theo thời gian, run và object

### 3.1. Hai ảnh trạng thái, không trộn chúng thành một thời điểm

Đây là **bản ghi mô phỏng do tác giả đặt**, không phải định dạng log SAP và không phải diễn giải tự động mọi trường hợp runtime.

| Quan sát | Trạng thái run được ghi nhận | H | I | C | P | X | O |
|---|---|---|---|---|---|---|---|
| 08:05, `OBS_1` | `Running (Failed Objects)` | Completed | Failed | Completed | Completed | Running | Completed |
| 08:06, `OBS_2` | `Failed` | Completed | Failed | Completed | Completed | Completed | Completed |

Ở `OBS_1`, X còn chạy, nên không gọi toàn bộ bảng còn lại là đã hoàn tất. Bảng đối chiếu dữ liệu của bài được chốt theo `OBS_2`. Nhãn lỗi của run không có nghĩa H, C, P, X, O đều lỗi vận chuyển. Nó cũng không có nghĩa năm bảng đó đủ điều kiện dùng chung với I.

### 3.2. Nhật ký và chi tiết đối tượng tổng hợp

```text
SIMULATION ONLY — not SAP log syntax, not SAP error codes
observation=OBS_2 observedAt=2026-12-16T08:06:00Z
space=TRAIN_SD flow=RF_SD_COHORT run=RUN_C17_01 load=INITIAL_ONLY

object=OBJ_H snapshot=H17 cohort=C17 state=Completed
object=OBJ_I snapshot=I17 cohort=C17 state=Failed
  partition=SIM_P2 diagnostic=SIM_PARTITION_READ_TIMEOUT
  lastMessage="No response for this synthetic partition within the test window"
  correlation=SIM_CORR_I_P2_01
object=OBJ_C snapshot=C16_REF cohort=C16 state=Completed
  configuredInput=SIM_CUSTOMER_EXPORT_C16
object=OBJ_P snapshot=P17 cohort=C17 state=Completed
object=OBJ_X snapshot=X17 cohort=C17 state=Completed
object=OBJ_O snapshot=O17 cohort=C17 state=Completed

fixturePartitionMap OBJ_I/SIM_P2:
  [100,1000,2026,B02,20]
  [100,2000,2026,B04,10]
readOnlyTargetCapture=SIM_TARGET_OBS_2
```

`SIM_P2` và ánh xạ hai khóa là dữ kiện riêng của fixture. Không suy luận rằng Datasphere luôn cho phép suy ra khóa nghiệp vụ từ partition ID, hoặc mọi lỗi partition đều để đích nguyên vẹn. Bài đã cung cấp riêng ảnh đích read-only với sáu dòng hiện hữu; bằng chứng đó mới dùng để xác định hai khóa đang thiếu.

SAP cung cấp metrics theo replication object, với thông tin partition và mã tương quan phục vụ điều tra. Tài liệu cũng phân biệt số thao tác delta tích lũy và số bản ghi của một lần delta. Vì vậy cần giữ đúng cấp và kỳ của bộ đếm; không coi số thao tác là số dòng cuối cùng trong bảng. [SAP: Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md)

### 3.3. Sổ bằng chứng tối thiểu

| ID | Bằng chứng trong bài | Điều có thể kết luận | Điều chưa được kết luận |
|---|---|---|---|
| E1 | Manifest nguồn yêu cầu theo từng bảng | Biết phạm vi và phiên bản cần so | Không chứng minh đích đã đúng |
| E2 | OBS_2 của RUN_C17_01 | I được báo lỗi; năm đối tượng khác báo hoàn tất | Không chứng minh mọi khóa và số tiền của năm bảng đúng |
| E3 | Thông điệp I và mã tương quan giả lập | Lỗi được ghi tại bước đọc SIM_P2 | Chưa biết nguyên nhân hạ tầng sâu hơn |
| E4 | Ảnh đích chốt lúc 08:06 | Có thể so tập khóa và số tiền trên ảnh này | Không khẳng định đích không thay đổi sau 08:06 |
| E5 | Bản chụp đầu vào của C | C dùng ảnh cũ, không phải ảnh cần cho C17 | Chưa cho phép tự sửa cấu hình |
| E6 | Đồ thị phụ thuộc báo cáo | Biết sản phẩm nào cần giữ lại | Không cho phép xóa dữ liệu hay dừng mọi luồng |

Trong môi trường thật, trước tiên chọn đúng space, flow và run trong màn hình chi tiết. SAP mô tả danh sách run, thông điệp của run, chi tiết lỗi và khả năng tải run details; đây là nguồn kiểm tra chứ không phải lý do tự phát tán log. Chỉ lấy phần cần thiết theo quyền được cấp, bảo vệ dữ liệu nhạy cảm và chỉ chuyển cho người nhận đã được phép. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

### 3.4. Khóa định danh của một phát hiện

Một câu “bảng I bị lỗi” thiếu ngữ cảnh. Tối thiểu ghi:

```text
(TRAIN_SD, RF_SD_COHORT, RUN_C17_01, OBJ_I, OBS_2,
 sourceSnapshot=I17, targetCapture=SIM_TARGET_OBS_2,
 observedAt=2026-12-16T08:06:00Z)
```

Với một nhận xét về dữ liệu, thêm phạm vi client/company/year, bộ khóa so sánh và đơn vị tiền tệ. Với một nhận xét về partition, thêm mã tương quan của đúng đối tượng; không lấy lỗi cùng tên từ run cũ làm bằng chứng của run mới.

## 4. Khoanh vùng theo hai trục: vận hành và khả năng sử dụng

### 4.1. Lập ma trận đối tượng trước khi tìm thủ phạm

| Object | Trạng thái OBS_2 | Ảnh yêu cầu → ảnh quan sát | Nguồn → đích | Đánh giá có căn cứ |
|---|---|---|---:|---|
| H | Hoàn tất | H17 → H17 | 5 → 5 | Chưa thấy sai lệch sau kiểm tra khóa và giá trị |
| I | Lỗi | I17 → I17 | 8 → 6 | Thiếu hai khóa, có bằng chứng lỗi tại SIM_P2 |
| C | Hoàn tất | C17_REF → C16_REF | 5 → 4 | Sai cohort và thiếu C05 so với hợp đồng C17 |
| P | Hoàn tất | P17 → P17 | 4 → 4 | Chưa thấy sai lệch trong phạm vi kiểm tra |
| X | Hoàn tất | X17 → X17 | 2 → 2 | Đúng ngày, cặp tiền và giá trị của fixture |
| O | Hoàn tất | O17 → O17 | 2 → 2 | Đúng khóa đơn vị của phạm vi đã chốt |

Từ ma trận, có hai vấn đề cần giao đúng chủ sở hữu:

1. **I: sự cố vận hành có thiếu dữ liệu tại ảnh đích.** Phạm vi đã khoanh là `OBJ_I`, cụ thể bằng chứng gắn với `SIM_P2`. Chưa đủ cơ sở gọi nguyên nhân gốc là mạng, tài nguyên hay lỗi connector.
2. **C: sai phiên bản đầu vào.** Đối tượng nạp được ảnh cũ theo cấu hình ghi nhận. Vấn đề này có thể tồn tại ngay cả khi toàn run không còn lỗi kỹ thuật.

Không gộp thành câu “kết nối hỏng nên cả sáu bảng sai”. Cũng không bỏ qua C chỉ vì màn hình không báo đỏ ở dòng C.

### 4.2. Tìm nơi thất bại sớm nhất đã được chứng minh

Phân biệt ba lớp phát biểu:

| Lớp | Ví dụ đúng trong ca này | Cách kiểm chứng tiếp |
|---|---|---|
| Quan sát | Log tổng hợp ghi timeout ở I/SIM_P2 | Đối chiếu mã run, object, partition và thời điểm |
| Giả thuyết | Bước lấy phần dữ liệu này gặp gián đoạn tạm thời | Chủ sở hữu kiểm tra bằng chứng hệ thống được phép xem |
| Nguyên nhân đã xác nhận | Chưa có trong dữ kiện bài | Cần bằng chứng độc lập và xác nhận của bên chịu trách nhiệm |

H, P, X, O nạp được là bằng chứng chống lại giả thuyết “mọi truy cập qua kết nối này đều không hoạt động trong toàn cửa sổ”. Nó không phủ định sự cố chập chờn, quyền riêng của I hoặc vấn đề chỉ xuất hiện ở một phần dữ liệu. Đừng đổi một suy luận có điều kiện thành khẳng định tuyệt đối.

Nếu chỉ thấy một thông điệp cuối kiểu “object replication failed”, hãy tìm bước lỗi cụ thể hơn trong **cùng run**. Nếu không có bằng chứng chi tiết do hết thời gian lưu hoặc thiếu quyền, kết luận phải dừng ở mức đã biết. Không tự thử mật khẩu, mở rộng quyền hay tạo một run mới chỉ để có thêm log.

### 4.3. Đếm dòng, so khóa, rồi so giá trị

Ba phép kiểm tra bổ sung cho nhau:

1. **Số dòng:** nhanh chóng phát hiện I thiếu 2 và C thiếu 1 so với nguồn yêu cầu.
2. **Tập khóa và tính duy nhất:** xác định I thiếu chính xác B02/20 và B04/10, không có khóa thừa hay khóa trùng trong ảnh quan sát.
3. **Giá trị trên cùng khóa:** tránh trường hợp đủ khóa nhưng `Amount`, `Currency`, khách hàng hoặc thuộc tính bị đổi.

Khóa I phải bao gồm client, company, year, doc và item. Chỉ dùng `doc + item` có thể gộp nhầm chứng từ của hai công ty hoặc hai năm. Trong mã thực hành, khóa được biểu diễn bằng JSON của một mảng các trường, không nối chuỗi tùy ý bằng dấu gạch dễ gây va chạm.

Không dùng `DISTINCT` ở đầu phép đối chiếu để che trùng khóa. Nếu có hai dòng cùng khóa, phải báo số lượng trùng trước. Việc tự chọn một dòng bằng `MIN`, `MAX` hoặc “dòng cuối” cần một quy tắc nghiệp vụ riêng, không có trong bài này.

### 4.4. Bảng số tiền đúng cấp hạt

| Currency | Nguồn I17 | Đích I tại OBS_2 | Thiếu ở đích | Khóa giải thích phần thiếu |
|---|---:|---:|---:|---|
| VND | 4.500.000 | 4.200.000 | 300.000 | 100 / 1000 / 2026 / B02 / 20 |
| USD | 300 | 150 | 150 | 100 / 2000 / 2026 / B04 / 10 |

Kiểm tra phép tính:

- VND nguồn: 1.000.000 + 500.000 + 700.000 + 300.000 + 2.000.000 = 4.500.000.
- USD nguồn: 100 + 50 + 150 = 300.
- Đích thiếu đúng 300.000 VND và 150 USD theo hai khóa đã chỉ ra.

Không viết “thiếu 300.150” hoặc “tổng nguồn 4.500.300” như một đại lượng tiền. Đó là cộng lẫn tiền tệ, không phải kiểm soát tài chính.

Trong dữ liệu thật có số lẻ, dùng kiểu số thập phân cố định hoặc quy ước đơn vị nhỏ nhất phù hợp từng đồng tiền và nghiệp vụ. Không dùng một sai số tùy ý để làm phép đối chiếu qua cổng. Fixture này cố ý dùng số nguyên an toàn để người học tập trung vào ranh giới đối tượng.

### 4.5. Cùng số dòng, cùng tổng tiền vẫn có thể sai

Giả sử một người thay B02/20 bằng một dòng khác cùng 300.000 VND. Số dòng và tổng VND không đổi, nhưng khóa chứng từ sai. Hoặc họ sửa nhóm khách hàng C01 từ Retail sang Wholesale: tiền fact không đổi nhưng báo cáo theo phân khúc sai.

Vì thế các kiểm soát phải bám vào sản phẩm:

- Đối với doanh thu tổng: khóa dòng, đồng tiền, giá trị và phạm vi chứng từ.
- Đối với doanh thu theo khách hàng: thêm tính đúng của liên kết H→C và thuộc tính phân nhóm.
- Đối với quy đổi tiền: thêm ngày hiệu lực, chiều quy đổi và tỷ giá đúng phiên bản.
- Đối với báo cáo theo công ty: không bỏ client hoặc company khỏi khóa liên kết.

Đây là lý do I và C đều nằm trong phạm vi chưa đạt, dù biểu hiện vận hành khác nhau.

## 5. Từ đối tượng lỗi đến ảnh hưởng xuống báo cáo

### 5.1. Đồ thị phụ thuộc của riêng tình huống

```mermaid
flowchart LR
    I["I: Dòng doanh thu"] --> V["Mô hình doanh thu theo khách hàng"]
    H["H: Đầu chứng từ"] --> V
    C["C: Khách hàng"] --> V
    P["P: Sản phẩm"] --> V
    O["O: Công ty"] --> V
    V --> R["SALES_CERTIFIED_C17"]
    X["X: Tỷ giá"] --> Q["Quy đổi minh họa sang VND"]
    V --> Q
    Q --> R
    G["Cổng kiểm chứng: đang giữ lại"] -.-> R
```

Sơ đồ mô tả quan hệ logic trong ca học, không khẳng định các bảng trong cùng replication flow có thứ tự thực thi như mũi tên. Cũng không thay thế công cụ phân tích phụ thuộc của tenant thật. Cần xác định thêm mọi consumer thực tế trong phạm vi quyền đọc, không chỉ câu chuyện đang mở trên màn hình.

### 5.2. Một bảng fact lỗi và một bảng reference cũ gây hai dạng sai khác nhau

**I thiếu dòng** làm doanh thu thô thiếu ngay trước khi join: VND còn 4.200.000 và USD còn 150. Dù mọi bảng tham chiếu đều đúng, vẫn không được chứng nhận tổng nguồn.

**C thiếu C05** làm dòng B05/10 trị giá 2.000.000 VND không tìm được khách hàng. Với inner join, dòng đó biến mất khỏi kết quả. Với left join, dòng còn tồn tại nhưng phân khúc khách hàng là chưa xác định. Đổi loại join không làm C trở thành đúng phiên bản.

| Kết quả tại OBS_2 | Số dòng I được giữ | VND | USD | Kết luận |
|---|---:|---:|---:|---|
| I thô | 6 | 4.200.000 | 150 | Thiếu hai dòng giao dịch |
| I nối H, C bằng inner join theo khóa đúng | 5 | 2.200.000 | 150 | Mất thêm B05/10 do C05 vắng mặt |
| I nối H, C bằng left join | 6 | 4.200.000 | 150 | Có một dòng không có phân khúc; không đạt cổng |
| Bộ nguồn kỳ vọng | 8 | 4.500.000 | 300 | Mốc so, chưa phải kết quả đích hiện tại |

Không mô tả left join như cách “sửa được lỗi” và không gán C05 về một phân khúc có sẵn để làm mất cảnh báo. Nếu thiết kế sản phẩm cho phép nhóm “Chưa xác định”, chính sách đó phải được phê duyệt, có giới hạn và không được dùng để che sai cohort. Trong hợp đồng C17 của bài, tham chiếu bắt buộc đầy đủ nên cả hai cách join đều chưa được chứng nhận.

### 5.3. Tách đối chiếu nguyên tệ khỏi phép quy đổi

Tỷ giá X17 chỉ dùng để minh họa tác động sau khi đã kiểm tra nguyên tệ. Quy ước: số VND = số nguyên tệ × tỷ giá “từ tiền gốc sang VND”, ngày 2026-12-16. Không suy diễn quy tắc này thành quy tắc tỷ giá chuẩn cho mọi báo cáo SAP.

| Bộ dữ liệu | Phép tính minh họa | VND sau quy đổi |
|---|---|---:|
| Nguồn đầy đủ | 4.500.000 + 300 × 25.000 | 12.000.000 |
| Đích thô hiện tại | 4.200.000 + 150 × 25.000 | 7.950.000 |
| Đích sau inner join làm mất C05 | 2.200.000 + 150 × 25.000 | 5.950.000 |

Khoảng thiếu giữa nguồn và đích thô là 4.050.000 VND theo quy ước này: 300.000 VND + 150 USD × 25.000. Khoảng mất thêm vì liên kết khách hàng là 2.000.000 VND. Không trừ các tổng đã quy đổi để thay cho việc chỉ ra khóa và đồng tiền gây chênh lệch.

### 5.4. Phạm vi giữ lại không nhất thiết là mọi sản phẩm

Báo cáo được chứng nhận của C17 phụ thuộc I và C, nên phải giữ lại. Nếu có một sản phẩm độc lập chỉ dùng P và O, nó không tự động bị kết luận sai chỉ vì cùng nằm trong flow. Nhưng muốn phát hành sản phẩm độc lập đó vẫn cần kiểm chứng hợp đồng riêng và đúng thẩm quyền; bài này không cấp quyền công bố bất kỳ sản phẩm nào.

Ngược lại, bảng I đã được sửa không có nghĩa báo cáo theo phân khúc đã dùng được: C vẫn cũ. Một cổng chỉ kiểm tra “không còn object đỏ” sẽ bỏ sót chính lỗi thứ hai này.

## 6. Lập phương án phục hồi nhỏ nhất, không retry mù

### 6.1. Phân biệt tự phục hồi với tái khởi tạo

SAP mô tả replication flow có thể tự tiếp tục tại điểm gián đoạn khi gặp một số lỗi kỹ thuật tạm thời. Điều đó không phải là cam kết sửa được lỗi cấu hình hay dữ liệu. Không nên áp dụng nguyên xi hành vi của data flow cho replication flow. [SAP: Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md)

Tài liệu thao tác run của SAP phân biệt resume và restart ở cấp object: restart nạp lại từ đầu, không đồng nghĩa tiếp tục phần còn dở. Tài liệu hiện tại còn nêu hạn chế của thao tác này khi `Delta Load Run` đặt `At Scheduled Time`. Trước thao tác thật phải kiểm tra đúng loại nạp, cài đặt, phiên bản và hướng dẫn tương ứng. Ca này chỉ đề xuất xử lý cho bộ `Initial Only`, không thực hiện nút nào. [SAP: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md)

### 6.2. Ma trận hành động đề xuất

| Phạm vi | Việc phân tích read-only có thể làm trong bài | Đề xuất cho người vận hành có quyền | Điều không nên làm |
|---|---|---|---|
| I | So khóa, tiền và thông điệp của SIM_P2 | Xác nhận nguyên nhân tại bước đọc; chọn phương thức phục hồi object phù hợp, đánh giá nạp lại từ đầu | Restart cả flow vì thấy run đỏ; khẳng định chỉ hai dòng sẽ bị nạp lại |
| C | So đầu vào C16_REF với manifest C17_REF | Chủ sở hữu xác nhận nguồn đúng và kế hoạch sửa đầu vào; sau đó kiểm chứng lại C | Lặp lại cùng nguồn cũ và mong có C05 |
| H, P, X, O | Lưu bằng chứng đã so với C17 | Giữ nguyên trừ khi có bằng chứng mới hoặc ràng buộc phục hồi buộc thay đổi | Nạp lại mọi bảng “cho đồng bộ” mà không phân tích |
| Báo cáo C17 | Chỉ ra hai loại ảnh hưởng và giữ cổng | Chỉ xem xét mở lại sau toàn bộ kiểm soát đạt | Dùng tổng gần đúng hoặc nhãn thành công để phát hành |

“Nhỏ nhất” không có nghĩa mặc định thao tác được đúng một partition. Nó nghĩa là không mở rộng ngoài phạm vi có bằng chứng và khả năng sản phẩm hỗ trợ. Dù lỗi nằm tại SIM_P2, quyền và tính năng phục hồi có thể chỉ cho phép tái nạp cả object I; cần nêu rõ chi phí và rủi ro đó.

### 6.3. Điều kiện trước bất kỳ đề nghị chạy lại nào

1. Chốt đúng run, ảnh nguồn, ảnh đích và bằng chứng lỗi hiện có để không mất dấu sau phục hồi.
2. Xác nhận trạng thái hiện hành, không khởi động chồng trong lúc hệ thống còn xử lý hoặc tự thử lại.
3. Phân biệt lỗi tạm thời, sai đầu vào, thay đổi lược đồ và thiếu quyền; chưa biết thì ghi chưa biết.
4. Hiểu tác động lên dữ liệu đích: nạp lại, xóa/làm sạch, giữ trạng thái và khả năng ảnh hưởng consumer phải được chủ sở hữu xác nhận.
5. Xác nhận ảnh nguồn cần dùng còn tồn tại hoặc có cách đối chiếu tương đương được chấp thuận.
6. Lập kiểm tra sau phục hồi theo từng bảng, không chỉ một tổng tiền cuối.
7. Có người thực hiện được ủy quyền và giữ cổng sản phẩm cho đến khi hoàn tất kiểm chứng.

Nếu ảnh I17 không còn và chỉ có I18, không tự coi “mới hơn” là đạt C17. Phải xác lập một bộ cohort mới có các bảng tham chiếu tương thích hoặc một quy tắc đối chiếu lại được chấp thuận. Không ghép tùy tiện I18 với C17 rồi ghi PASS.

### 6.4. Cổng chưa công bố của ca học

Một bộ chỉ được đánh dấu **đủ điều kiện đề nghị chứng nhận** khi cùng lúc đạt:

- Đúng sáu bảng và phạm vi đã định; không thay đổi đầu vào trong lúc đối chiếu.
- Trạng thái kỹ thuật phù hợp với loại nạp; trong ca `Initial Only` này tất cả phải hoàn tất.
- Từng bảng dùng đúng ảnh trong manifest và thuộc C17.
- Không thiếu khóa, thừa khóa, trùng khóa hoặc sai giá trị trên các trường cần kiểm chứng.
- I khớp 8 khóa, 4.500.000 VND và 300 USD; không cộng lẫn tiền.
- Mọi liên kết bắt buộc I→H, I→P, H→C, H→O và tiền tệ→X đều đầy đủ, duy nhất.
- Báo cáo sau join không mất hoặc nhân dòng; phép quy đổi nếu dùng khớp đúng hợp đồng X17.
- Bằng chứng và phê duyệt cần thiết đã được người có thẩm quyền xem xét.

Bộ kiểm tra trong phần tiếp theo chỉ tính **tính sẵn sàng về dữ liệu của fixture**. Giá trị `true` không gửi lệnh công bố, không thay thế phê duyệt và không xác nhận một tenant SAP thật.

## 7. Thực hành read-only hoàn toàn trong bộ nhớ

### 7.1. Phạm vi kiểm tra của oracle

Oracle kiểm tra sáu kết luận bổ sung cho nhau, với dữ kiện đã chốt trong fixture:

- Trạng thái vận hành và hợp đồng dữ liệu được đánh giá riêng theo từng object.
- Khóa thiếu ở I giải thích chênh lệch nguyên tệ, không suy chỉ từ counter.
- C hoàn tất nhưng sai cohort vẫn bị giữ lại; chạy lại cùng ảnh cũ không sửa đầu vào.
- Inner join và left join bộc lộ tác động khác nhau nhưng không thay nghĩa vụ đủ reference.
- Chỉ sửa I chưa đủ mở cổng khi C vẫn cũ.
- Phạm vi chưa có bằng chứng cần thay đổi được giữ riêng với nguyên nhân timeout chưa xác nhận.

Có thể tính bằng bảng ở trên. Đoạn JavaScript sau là **oracle học tập** để kiểm tra lại đáp án và một số tình huống âm. Nó chỉ tạo, đọc và sao chép các mảng trong bộ nhớ. Không có thư viện SAP, URL, thông tin đăng nhập, lệnh SQL, truy cập file, lệnh quản trị hoặc lệnh ghi đích. Nếu chạy, dùng Node.js có `structuredClone`; không dán vào console của tenant hay môi trường sản xuất.

### 7.2. Fixture và bộ kiểm tra

```javascript
const assert = require('node:assert/strict');
const clone = x => structuredClone(x);
const tableNames = ['H', 'I', 'C', 'P', 'X', 'O'];
const keys = {
  H: ['client', 'company', 'year', 'doc'],
  I: ['client', 'company', 'year', 'doc', 'item'],
  C: ['client', 'customer'],
  P: ['client', 'product'],
  X: ['rateDate', 'from', 'to'],
  O: ['client', 'company']
};
const rowKey = (row, fields) => JSON.stringify(fields.map(f => row[f]));
const source = {
  H: [
    ['1000', 'B01', 'C01', 'VND'],
    ['1000', 'B02', 'C02', 'VND'],
    ['2000', 'B03', 'C03', 'USD'],
    ['2000', 'B04', 'C04', 'USD'],
    ['1000', 'B05', 'C05', 'VND']
  ].map(([company, doc, customer, currency]) => ({
    client: '100', company, year: '2026', doc, customer, currency
  })),
  I: [
    ['1000', 'B01', '10', 'P10', 'VND', 1000000],
    ['1000', 'B01', '20', 'P20', 'VND', 500000],
    ['1000', 'B02', '10', 'P20', 'VND', 700000],
    ['1000', 'B02', '20', 'P30', 'VND', 300000],
    ['2000', 'B03', '10', 'P10', 'USD', 100],
    ['2000', 'B03', '20', 'P30', 'USD', 50],
    ['2000', 'B04', '10', 'P40', 'USD', 150],
    ['1000', 'B05', '10', 'P40', 'VND', 2000000]
  ].map(([company, doc, item, product, currency, amount]) => ({
    client: '100', company, year: '2026', doc, item,
    product, currency, amount
  })),
  C: [
    ['C01', 'Retail'], ['C02', 'Retail'],
    ['C03', 'Wholesale'], ['C04', 'Wholesale'], ['C05', 'Retail']
  ].map(([customer, segment]) => ({client: '100', customer, segment})),
  P: [['P10', 'A'], ['P20', 'A'], ['P30', 'B'], ['P40', 'B']]
    .map(([product, group]) => ({client: '100', product, group})),
  X: [
    {rateDate: '2026-12-16', from: 'VND', to: 'VND', rate: 1},
    {rateDate: '2026-12-16', from: 'USD', to: 'VND', rate: 25000}
  ],
  O: [{client: '100', company: '1000', region: 'VN'},
      {client: '100', company: '2000', region: 'US'}]
};
const expectedSnapshot = {
  H: 'H17', I: 'I17', C: 'C17_REF', P: 'P17', X: 'X17', O: 'O17'
};
const goodMeta = Object.fromEntries(tableNames.map(t => [t, {
  state: 'Completed', snapshot: expectedSnapshot[t], cohort: 'C17'
}]));
const observed = clone(source);
observed.I = observed.I.filter(r => !(
  (r.doc === 'B02' && r.item === '20') ||
  (r.doc === 'B04' && r.item === '10')
));
observed.C = observed.C.filter(r => r.customer !== 'C05');
const observedMeta = clone(goodMeta);
observedMeta.I.state = 'Failed';
observedMeta.C.snapshot = 'C16_REF';
observedMeta.C.cohort = 'C16';

function buckets(rows, fields) {
  const result = new Map();
  for (const row of rows) {
    const k = rowKey(row, fields);
    if (!result.has(k)) result.set(k, []);
    result.get(k).push(row);
  }
  return result;
}
// Thứ tự thuộc tính không ảnh hưởng phép so giá trị của fixture phẳng.
const canonical = row => JSON.stringify(
  Object.keys(row).sort().map(k => [k, row[k]])
);
function compareTable(t, rows, metadata) {
  const wanted = buckets(source[t], keys[t]);
  const actual = buckets(rows, keys[t]);
  assert([...wanted.values()].every(v => v.length === 1));
  const missing = [...wanted.keys()].filter(k => !actual.has(k));
  const extra = [...actual.keys()].filter(k => !wanted.has(k));
  const duplicate = [...actual].filter(([, v]) => v.length > 1)
    .map(([k]) => k);
  const changed = [...wanted].filter(([k, v]) =>
    actual.has(k) && actual.get(k).length === 1 &&
    canonical(v[0]) !== canonical(actual.get(k)[0])
  ).map(([k]) => k);
  const m = metadata || {};
  const stateOK = m.state === 'Completed';
  const snapshotOK = m.snapshot === expectedSnapshot[t];
  const cohortOK = m.cohort === 'C17';
  return {
    sourceRows: source[t].length, targetRows: rows.length,
    missing, extra, duplicate, changed, stateOK, snapshotOK, cohortOK,
    pass: stateOK && snapshotOK && cohortOK &&
      !missing.length && !extra.length && !duplicate.length && !changed.length
  };
}
function totals(rows) {
  const result = {};
  for (const r of rows) {
    assert(Number.isSafeInteger(r.amount));
    result[r.currency] = (result[r.currency] || 0) + r.amount;
    assert(Number.isSafeInteger(result[r.currency]));
  }
  return result;
}
const sameOn = (a, b, fields) => rowKey(a, fields) === rowKey(b, fields);
const matches = (rows, row, fields) => rows.filter(x => sameOn(x, row, fields));
function fxMatches(data, currency) {
  return data.X.filter(x => x.rateDate === '2026-12-16' &&
    x.from === currency && x.to === 'VND');
}
function convertIllustration(rows, data) {
  let result = 0;
  for (const r of rows) {
    const fx = fxMatches(data, r.currency);
    if (fx.length !== 1) return null;
    assert(Number.isSafeInteger(fx[0].rate));
    result += r.amount * fx[0].rate;
    assert(Number.isSafeInteger(result));
  }
  return result;
}
function inspect(data, metadata) {
  const tables = Object.fromEntries(tableNames.map(t =>
    [t, compareTable(t, data[t], metadata[t])]
  ));
  const dependencyIssues = [];
  const innerIHC = [];
  const unresolvedCustomerItems = [];
  for (const i of data.I) {
    const h = matches(data.H, i, keys.H);
    const p = matches(data.P, i, keys.P);
    if (h.length !== 1) dependencyIssues.push('I->H:' + rowKey(i, keys.I));
    if (p.length !== 1) dependencyIssues.push('I->P:' + rowKey(i, keys.I));
    if (h.length === 1) {
      const c = matches(data.C, h[0], keys.C);
      if (c.length === 1) innerIHC.push(i);
      else unresolvedCustomerItems.push(rowKey(i, keys.I));
      if (h[0].currency !== i.currency)
        dependencyIssues.push('I/H currency:' + rowKey(i, keys.I));
    }
  }
  for (const h of data.H) {
    if (matches(data.C, h, keys.C).length !== 1)
      dependencyIssues.push('H->C:' + rowKey(h, keys.H));
    if (matches(data.O, h, keys.O).length !== 1)
      dependencyIssues.push('H->O:' + rowKey(h, keys.H));
  }
  for (const currency of new Set(data.I.map(i => i.currency))) {
    if (fxMatches(data, currency).length !== 1)
      dependencyIssues.push('I->X:' + currency);
  }
  return {
    tables, dependencyIssues, unresolvedCustomerItems,
    sourceTotals: totals(source.I), targetTotals: totals(data.I),
    innerIHCRows: innerIHC.length, innerIHCTotals: totals(innerIHC),
    rawConvertedVND: convertIllustration(data.I, data),
    innerConvertedVND: convertIllustration(innerIHC, data),
    dataReadyForReview: tableNames.every(t => tables[t].pass) &&
      dependencyIssues.length === 0
  };
}

const first = inspect(observed, observedMeta);
assert.deepEqual(tableNames.filter(t => !first.tables[t].pass), ['I', 'C']);
assert.deepEqual(first.tables.I.missing, [
  rowKey(source.I[3], keys.I), rowKey(source.I[6], keys.I)
]);
assert.deepEqual(first.tables.C.missing, [rowKey(source.C[4], keys.C)]);
assert.deepEqual(first.sourceTotals, {VND: 4500000, USD: 300});
assert.deepEqual(first.targetTotals, {VND: 4200000, USD: 150});
assert.deepEqual(first.innerIHCTotals, {VND: 2200000, USD: 150});
assert.equal(first.innerIHCRows, 5);
assert.equal(first.unresolvedCustomerItems.length, 1);
assert.equal(first.dependencyIssues.length, 1);
assert.equal(first.rawConvertedVND, 7950000);
assert.equal(first.innerConvertedVND, 5950000);
assert.equal(first.dataReadyForReview, false);

// Phục hồi I giả lập: chỉ thay bản sao trong bộ nhớ, C vẫn cũ.
const onlyIFixed = clone(observed);
onlyIFixed.I = clone(source.I);
const onlyIMeta = clone(observedMeta);
onlyIMeta.I = clone(goodMeta.I);
const afterI = inspect(onlyIFixed, onlyIMeta);
assert.equal(afterI.tables.I.pass, true);
assert.equal(afterI.tables.C.pass, false);
assert.equal(afterI.dataReadyForReview, false);
assert.equal(afterI.rawConvertedVND, 12000000);

// Bộ chuẩn đủ điều kiện đề nghị xem xét, không phải lệnh công bố.
const good = inspect(clone(source), clone(goodMeta));
assert.equal(good.dataReadyForReview, true);
assert.equal(good.innerIHCRows, 8);
assert.equal(good.rawConvertedVND, 12000000);
assert.equal(good.innerConvertedVND, 12000000);

// N1: Số dòng không đổi nhưng nhân một khóa, làm mất khóa khác.
const duplicateCase = clone(source);
duplicateCase.I[7] = clone(duplicateCase.I[0]);
const n1 = inspect(duplicateCase, goodMeta);
assert.equal(n1.tables.I.targetRows, 8);
assert.equal(n1.tables.I.duplicate.length, 1);
assert.equal(n1.tables.I.missing.length, 1);
assert.equal(n1.dataReadyForReview, false);

// N2: Đủ khóa, cùng số dòng nhưng tiền bị sửa.
const amountCase = clone(source);
amountCase.I[1].amount = 600000;
const n2 = inspect(amountCase, goodMeta);
assert.equal(n2.tables.I.changed.length, 1);
assert.equal(n2.tables.I.missing.length, 0);
assert.equal(n2.dataReadyForReview, false);

// N3: Đủ khóa nhưng sai đơn vị tiền tệ.
const currencyCase = clone(source);
currencyCase.I[0].currency = 'USD';
const n3 = inspect(currencyCase, goodMeta);
assert.equal(n3.tables.I.changed.length, 1);
assert(n3.dependencyIssues.some(x => x.startsWith('I/H currency:')));
assert.equal(n3.dataReadyForReview, false);

// N4: Giá trị giống hệt nhưng metadata tỷ giá không đúng cohort.
const staleXMeta = clone(goodMeta);
staleXMeta.X.cohort = 'C16';
assert.equal(inspect(source, staleXMeta).dataReadyForReview, false);

// N5: Thiếu sản phẩm, giữ nguyên toàn bộ fact.
const productCase = clone(source);
productCase.P = productCase.P.filter(p => p.product !== 'P40');
const n5 = inspect(productCase, goodMeta);
assert(n5.dependencyIssues.filter(x => x.startsWith('I->P:')).length === 2);
assert.equal(n5.dataReadyForReview, false);

// N6: Không có bằng chứng phiên bản C, không tự cho qua.
const unknownMeta = clone(goodMeta);
delete unknownMeta.C;
assert.equal(inspect(source, unknownMeta).dataReadyForReview, false);

console.log('OBS_2: failed contract tables=I,C');
console.log('I missing keys=' + first.tables.I.missing.join(';'));
console.log('C missing key=' + first.tables.C.missing.join(';'));
console.log('Source: VND=4500000 USD=300');
console.log('Target: VND=4200000 USD=150');
console.log('Inner I-H-C: rows=5 VND=2200000 USD=150');
console.log('Converted illustration: source=12000000 raw=7950000 inner=5950000 VND');
console.log('Gates: observed=false only-I-fixed=false all-fixed=true');
console.log('Negative cases N1-N6: PASS (all correctly blocked)');
```

### 7.3. Kết quả mong đợi và giới hạn của oracle

```text
OBS_2: failed contract tables=I,C
I missing keys=["100","1000","2026","B02","20"];["100","2000","2026","B04","10"]
C missing key=["100","C05"]
Source: VND=4500000 USD=300
Target: VND=4200000 USD=150
Inner I-H-C: rows=5 VND=2200000 USD=150
Converted illustration: source=12000000 raw=7950000 inner=5950000 VND
Gates: observed=false only-I-fixed=false all-fixed=true
Negative cases N1-N6: PASS (all correctly blocked)
```

Các phép kiểm tra khẳng định tính nhất quán **bên trong fixture**, không mô phỏng giao thức truyền dữ liệu SAP. Trong ca thật còn cần chuẩn hóa kiểu ngày, số thập phân, giá trị null, quyền hiển thị, dấu hủy và quy tắc xử lý lịch sử theo hợp đồng. Đừng biến cách so hàng phẳng này thành khuyến nghị đối chiếu mọi bảng lớn bằng cách kéo toàn bộ dữ liệu về máy cá nhân.

Nhãn `only-I-fixed` không có nghĩa mã đã phục hồi một đối tượng SAP. Nó chỉ thay mảng I bằng bản nguồn đã biết trong bộ nhớ để kiểm tra lập luận: **sửa fact vẫn chưa đủ khi tham chiếu còn sai cohort**.

## 8. Sản phẩm mẫu: phiếu khoanh vùng và cổng nghiệm thu C17

### 8.1. Đường đi đầu-cuối và đầu ra

Đầu vào là manifest sáu bảng ở mục 2, OBS_2 và ảnh đích chốt 08:06 UTC của RUN_C17_01. Người phân tích đi từ cảnh báo run xuống OBJ_I/SIM_P2, đối chiếu khóa và tiền, kiểm tra cả các object hoàn tất, rồi lần theo H–C để phát hiện sai cohort. Sản phẩm bàn giao gồm ma trận mục 4.1, bảng chênh lệch nguyên tệ mục 4.4, ảnh hưởng join mục 5.2 và phiếu kết luận sau; không chỉ là ảnh màn hình có màu đỏ.

**Chưa đạt C17; không đề nghị công bố báo cáo kỳ mới.**

- **Ranh giới lỗi vận hành đã xác định:** OBJ_I của RUN_C17_01, thông điệp mô phỏng gắn với SIM_P2. Ảnh đích OBS_2 thiếu hai khóa so I17. Nguyên nhân sâu hơn chưa được xác nhận.
- **Ranh giới sai hợp đồng bổ sung:** OBJ_C đã nạp ảnh C16_REF, không phải C17_REF. Thiếu C05 so bộ cần kiểm chứng, khiến B05/10 không gắn được khách hàng.
- **Sai lệch fact nguyên tệ:** thiếu 300.000 VND và 150 USD. Inner join H–C mất thêm 2.000.000 VND, không được gộp vào lỗi vận chuyển I.
- **Chưa có bằng chứng cần thay đổi:** H, P, X, O trong ảnh và phạm vi đã so.
- **Đề xuất:** xác nhận nguyên nhân và phương án phục hồi I ở cấp phù hợp; xác nhận đúng đầu vào C17 cho C; giữ cổng; kiểm chứng lại bộ đầy đủ sau xử lý bởi người được ủy quyền.
- **Giới hạn:** chỉ dữ liệu tổng hợp, không phải log hoặc xác nhận runtime SAP; chưa thực hiện thay đổi hay liên hệ bên thứ ba.

### 8.2. Vì sao chọn thiết kế này?

| Quyết định | Lý do | Bằng chứng gắn với quyết định |
|---|---|---|
| Tách trục trạng thái kỹ thuật khỏi hợp đồng nguồn | I lỗi và C cũ cần hai hướng xử lý khác nhau; một nhãn run không phân loại được cả hai | I Failed/thiếu hai khóa; C Completed nhưng C16_REF và thiếu C05 |
| So từng bảng theo khóa đầy đủ trước khi join | Đếm kết quả join trước dễ quy nhầm mất dòng do reference thành lỗi vận chuyển fact | I thô 6 dòng; sau inner join còn 5, mất riêng B05/10 |
| Giữ nguyên tệ, chỉ quy đổi ở lớp minh họa riêng | Tránh cộng đơn vị không tương thích và giữ khả năng truy ngược khóa gây chênh lệch | Thiếu 300000 VND và 150 USD; quy đổi phần thiếu theo X17 là 4050000 VND |
| Thu hẹp đề xuất, nhưng không khẳng định phục hồi được một partition | Có bằng chứng tại SIM_P2 không đồng nghĩa sản phẩm cho phép nạp lại đúng hai khóa | Không đề nghị thay H/P/X/O; người có quyền xác nhận phương án I và đầu vào C |

### 8.3. Điều kiện chuyển trạng thái và ngoại lệ

| Given — Tiền điều kiện | When — Kiểm tra trên fixture | Then — Kết luận |
|---|---|---|
| OBS_2, đúng manifest C17 | I thiếu hai khóa; C dùng C16_REF | HOLD C17; ghi hai phát hiện riêng và giới hạn nguyên nhân |
| Chỉ thay I bằng I17 trong bộ nhớ, C vẫn C16_REF | Fact đủ 8 dòng nhưng H–C vẫn thiếu C05 | Tiếp tục HOLD; inner join còn 7 dòng, 2500000 VND và 300 USD |
| Bộ mảng và metadata đều đúng C17 | Sáu bảng khớp, khóa/giá trị/liên kết đều đạt, quy đổi minh họa bằng 12000000 VND | Đủ điều kiện đề nghị xem xét cho fixture; không tự công bố hay chứng nhận SAP runtime |
| Thiếu snapshot, metadata hoặc quyền đọc cần thiết | Không chứng minh được một điều kiện bắt buộc | Ghi chưa đủ bằng chứng và HOLD; không điền 0, đổi cohort hay mở rộng quyền để lách cổng |

**Nhánh ngoại lệ:** Nếu sau phục hồi chỉ còn I18 mà không thể dựng lại I17, không ghép I18 với các ảnh C17 rồi ký đạt. Chủ sở hữu phải chốt một cohort tương thích mới hoặc bằng chứng thay thế được chấp nhận, sau đó đối chiếu lại toàn bộ phạm vi phụ thuộc. Nếu chưa xác định được nguyên nhân timeout, phiếu vẫn chỉ nêu quan sát, không biến giả thuyết mạng thành kết luận đã xác nhận.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Vì sao sai trong ca này | Thay bằng |
|---|---|---|
| Lọc chỉ các dòng object lỗi | Không thấy C dùng ảnh cũ dù hoàn tất | Lập inventory tất cả object thuộc hợp đồng |
| Nhìn lần chạy mới nhất theo tên flow | Có thể lấy nhầm run khác với ảnh đích | Gắn mọi bằng chứng với run và thời điểm cụ thể |
| Cộng mọi số dòng của sáu bảng | Trộn cấp hạt và vai trò dữ liệu | Kiểm tra từng bảng, rồi từng quan hệ |
| Cộng VND với USD | Đơn vị không tương thích | So nguyên tệ; quy đổi ở bước riêng có hợp đồng |
| Đủ dòng là xong | Có thể vừa thiếu khóa vừa trùng/thừa khóa | So số dòng, tính duy nhất, hai chiều tập khóa và giá trị |
| Xem I thiếu 2 dòng là mất dữ liệu vĩnh viễn | Chỉ biết ảnh đích hiện thiếu; nguồn I17 vẫn có | Nêu phạm vi quan sát và kiểm tra khả năng phục hồi |
| Đổi inner join sang left join rồi mở cổng | Giữ dòng nhưng thiếu phân khúc, C vẫn cũ | Giữ cảnh báo chưa gắn được tham chiếu và xử lý C |
| Retry cả flow để đồng bộ | Nạp lại bảng tốt, có thể đọc mốc khác và làm mất dấu | Chọn phạm vi có bằng chứng và chốt mốc dữ liệu |
| Sửa/loại dòng sai tại đích để khớp tổng | Không sửa nguyên nhân và có thể phá kiểm toán | Đề nghị xử lý nguồn/cấu hình theo thẩm quyền, kiểm chứng lại |
| Kết luận lỗi mạng từ chữ timeout | Timeout chỉ là biểu hiện tại một bước | Phân biệt quan sát, giả thuyết và nguyên nhân được xác nhận |
| Lấy quyền rộng hơn để đọc mọi log | Vượt phạm vi và có thể lộ dữ liệu | Nhờ bên có quyền cung cấp phần bằng chứng cần thiết |
| Thấy oracle PASS thì công bố | Oracle chỉ kiểm tra dữ liệu tổng hợp trong bộ nhớ | Dùng như đáp án học tập, không thay phê duyệt thực tế |

### Khi nào cần dừng kết luận

Ghi **chưa đủ bằng chứng**, thay vì tự điền số 0 hoặc giả định thành công, nếu:

- Không biết ảnh đích được chụp lúc nào hoặc đích vẫn đổi trong lúc so.
- Không có mã run tương ứng với thông điệp lỗi.
- Không xác định được phiên bản nguồn cho một bảng bắt buộc.
- Không có quyền đọc phạm vi cần đối chiếu, hoặc có bộ lọc phân quyền chưa được tính đến.
- Metric không còn sẵn có, nhưng không có bộ kiểm soát thay thế đã được xác nhận.
- Nguồn và đích dùng bộ lọc, khóa, kiểu tiền hoặc thời gian khác nhau chưa được chuẩn hóa.

Thiếu bằng chứng không đồng nghĩa toàn bộ dữ liệu sai, nhưng đủ để **không cấp chứng nhận** theo hợp đồng này. Bước tiếp theo phải cụ thể: cần chủ sở hữu xác nhận mốc C, cung cấp ảnh đích đúng kỳ hoặc làm rõ phạm vi quyền; không yêu cầu “cho toàn quyền để kiểm tra”.

## Bài thực hành

Bảy ca dưới đây độc lập, không cộng dồn thay đổi. Chỉ tính trên bảng hoặc các bản sao trong bộ nhớ; đầu ra là phân tích/đề xuất, không phải thao tác SAP hay tin gửi người vận hành.

### Bài 1. Đặt tên chính xác cho vấn đề

**Đầu vào:** OBS_2, manifest và ảnh đích của ca chính. Một đồng nghiệp viết: “Run thất bại nên sáu bảng đều chưa nạp được. Khởi động lại cả flow là nhanh nhất.”

**Đầu ra:** Sửa nhận xét bằng tối đa bốn câu, tách lỗi vận hành, sai hợp đồng, phạm vi chưa cần thay đổi và điều còn thiếu bằng chứng.

<details>
<summary>Tự đối chiếu bài 1</summary>

Tại OBS_2 của RUN_C17_01, I được báo lỗi và ảnh đích thiếu hai khóa. H, C, P, X, O được báo hoàn tất, nhưng C không đạt hợp đồng C17 vì dùng ảnh C16_REF và thiếu C05. Chưa có bằng chứng cần nạp lại H, P, X, O. Chưa xác nhận nguyên nhân gốc của timeout hoặc phương thức phục hồi thích hợp, nên không đề nghị restart toàn flow chỉ dựa trên nhãn của run.

</details>

### Bài 2. So tập khóa trước tổng tiền

**Đầu vào:** Một ảnh I độc lập có tám dòng và tổng 4.500.000 VND, 300 USD; B02/20 bị thay bằng B99/20 cùng 300.000 VND, các trường còn lại không đổi.

**Đầu ra:** Nêu khóa thiếu/thừa theo đủ năm trường, liên kết cần kiểm tra, quyết định cổng và vì sao count/tổng không bắt được sai lệch.

<details>
<summary>Tự đối chiếu bài 2</summary>

Chưa đạt. Tập khóa có một khóa thiếu `100/1000/2026/B02/20` và một khóa thừa `100/1000/2026/B99/20` dù số dòng và tổng tiền trùng nhau. Cần so khóa đầy đủ gồm client, company, year, doc, item và kiểm tra liên kết lên H; B99 không có đầu chứng từ trong fixture. Không gán B99 về B02 hoặc loại dòng bằng một bộ lọc bổ sung chỉ để tổng khớp.

</details>

### Bài 3. Chỉ sửa bảng I

**Đầu vào:** Một bản sao độc lập đã có đủ tám dòng I17, trạng thái I hoàn tất; C vẫn là C16_REF với bốn khách hàng. Các bảng khác giữ đúng C17.

**Đầu ra:** Tính số dòng, tổng thô, tổng sau inner join H–C theo nguyên tệ và quy đổi minh họa; kết luận cổng kèm nguyên nhân.

<details>
<summary>Tự đối chiếu bài 3</summary>

I thô có tám dòng, tổng 4.500.000 VND và 300 USD; quy đổi minh họa bằng 12.000.000 VND. Inner join vẫn mất B05/10, nên còn 2.500.000 VND và 300 USD trên bảy dòng. Tổng quy đổi minh họa của inner join là 2.500.000 + 300 × 25.000 = 10.000.000 VND, thấp hơn nguồn 2.000.000 VND. Cổng vẫn giữ lại vì C sai phiên bản và liên kết bắt buộc chưa đầy đủ.

</details>

### Bài 4. Một đối tượng đang tự thử lại

**Đầu vào:** Một quan sát độc lập: I đang được hệ thống thử lại, chưa báo lỗi kết thúc; hai lần đếm đích lần lượt là 4 và 6, không có ảnh chốt tập khóa.

**Đầu ra:** Viết quyết định có/không cho hai đề xuất “thiếu đúng hai dòng cuối” và “mở run mới”, kèm bằng chứng còn cần và bước xử lý không gây chạy chồng.

<details>
<summary>Tự đối chiếu bài 4</summary>

Không. Hai số đếm ở hai thời điểm khác nhau không phải một ảnh nhất quán, cũng không chứng minh hai khóa còn thiếu hoặc phần đã bền vững. Ghi lại thời điểm và trạng thái, xem bằng chứng của đúng đối tượng, chờ hoặc chuyển người vận hành xử lý theo quy trình được phép. Không mở run chồng và không xem đích đang thay đổi là bộ đã đủ điều kiện chứng nhận.

</details>

### Bài 5. Một tham chiếu cũ nhưng giá trị không đổi

**Đầu vào:** Ca độc lập có hai dòng X tại đích và tỷ giá trùng X17, nhưng không có bằng chứng ảnh nguồn; metadata chỉ ghi cohort C16.

**Đầu ra:** Kết luận theo hợp đồng C17, chỉ rõ bằng chứng còn thiếu và điều kiện để một chính sách tái sử dụng tham chiếu không đổi được xem xét.

<details>
<summary>Tự đối chiếu bài 5</summary>

Theo hợp đồng nghiêm ngặt của ca C17, chưa được cho qua. Việc giá trị bằng nhau không chứng minh đã dùng đúng nguồn được yêu cầu. Cần xác nhận phiên bản hoặc một bằng chứng tương đương được chủ sở hữu chấp nhận; nếu có chính sách cho phép tái sử dụng tham chiếu không đổi thì chính sách đó phải tồn tại rõ ràng, không được tự đặt khi đang xử lý sự cố. Ca âm N4 kiểm tra đúng ranh giới này.

</details>

### Bài 6. Sai khác ở bảng sản phẩm

**Đầu vào:** Từ bộ nguồn đầy đủ C17, chỉ loại P40 khỏi P; giữ nguyên toàn bộ I. Đây không phải ca cộng thêm lỗi vào OBS_2.

**Đầu ra:** Đếm dòng fact bị ảnh hưởng, ghi đủ khóa, giải thích vì sao nạp lại I không sửa được, và nêu phạm vi kiểm chứng lại.

<details>
<summary>Tự đối chiếu bài 6</summary>

Hai dòng bị ảnh hưởng: 100/2000/2026/B04/10 và 100/1000/2026/B05/10. Chúng đều tham chiếu P40. I vẫn chứa đúng mã sản phẩm; thiếu dữ liệu ở P nên lặp lại I không tạo ra tham chiếu P40. Phải kiểm tra nguồn/phạm vi/phiên bản của P và đánh giá phục hồi P theo quyền hạn, rồi kiểm chứng liên kết và số dòng báo cáo. Ca âm N5 xác nhận hai liên kết I→P không đạt.

</details>

### Bài 7. Viết đề xuất có giới hạn

**Đầu vào:** Toàn bộ bằng chứng E1–E6 của ca chính tại OBS_2; chưa có phê duyệt thao tác và chưa có bằng chứng nguyên nhân sâu của timeout.

**Đầu ra:** Soạn đề xuất ngắn cho chủ sở hữu vận hành, không gửi hay thao tác thật. Phải có run, phạm vi, bằng chứng, điều chưa biết, việc cần xác nhận, những gì không đổi và điều kiện kiểm tra lại.

<details>
<summary>Mẫu tự đối chiếu bài 7</summary>

```text
Phạm vi: TRAIN_SD / RF_SD_COHORT / RUN_C17_01, ảnh OBS_2 08:06 UTC.

I: OBJ_I báo lỗi tại SIM_P2 với SIM_CORR_I_P2_01.
Ảnh đích thiếu B02/20 (300000 VND) và B04/10 (150 USD),
khóa đầy đủ đã được ghi trong bảng kiểm soát.
Chưa xác nhận nguyên nhân hạ tầng của timeout.
Đề nghị chủ sở hữu xác nhận lỗi hiện hành và lựa chọn phục hồi object
phù hợp; không giả định restart chỉ nạp lại hai khóa thiếu.

C: OBJ_C hoàn tất nhưng dùng C16_REF thay vì C17_REF và thiếu C05.
Đề nghị chủ sở hữu xác nhận đúng đầu vào C17 và kế hoạch xử lý C.
Không lặp lại cùng ảnh cũ rồi coi đó là đã sửa.

H/P/X/O: chưa thấy sai lệch trong phạm vi đã so; không đề nghị thay đổi.
Báo cáo C17 tiếp tục giữ lại. Kiểm chứng lại metadata, khóa, giá trị,
liên kết và số tiền theo currency trên ảnh chốt sau phục hồi.
Không có thao tác restart/deploy/publish nào được thực hiện trong báo cáo này.
```

Đây là mẫu nội dung để người học đánh giá, không phải một tin đã gửi cho người vận hành. Không điền log thật, hostname nội bộ, thông tin cá nhân hoặc bí mật vào một tài liệu đào tạo dùng chung.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi mở đáp án. Các câu hỏi kiểm tra ranh giới kết luận, không yêu cầu chạy lại thao tác hay lấy thêm log thật.

1. Vì sao trạng thái tổng hợp của run không thể thay ma trận kiểm chứng theo từng object?
2. Một object Completed đã chứng minh những gì, và chưa chứng minh điều gì về cohort nghiệp vụ?
3. Vì sao tên phiên bản cùng có số “17” không đủ để khẳng định snapshot nhất quán xuyên bảng?
4. Đổi inner join thành left join có làm dữ liệu tham chiếu trở thành đầy đủ không? Cần giữ tín hiệu nào?
5. Sự khác nhau giữa quan sát timeout, giả thuyết gián đoạn và nguyên nhân gốc đã xác nhận là gì?
6. Vì sao một counter thiếu hoặc không còn lưu không được ghi thành 0 trong phiếu chứng nhận?
7. Quyền xem log có đồng nghĩa quyền restart hoặc chia sẻ mọi log cho bất kỳ người nhận nào không?
8. Khi oracle trả dataReadyForReview=true, người học có thể tuyên bố SAP runtime đã được phục hồi và báo cáo đã công bố không?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

**Câu 1.** Trạng thái run tổng hợp nhiều đối tượng; một object có thể lỗi trong khi các object khác hoàn tất. Ma trận còn kiểm phiên bản, khóa và giá trị nên phát hiện được cả C sai cohort dù không có lỗi vận chuyển được chứng minh.

**Câu 2.** Completed báo bước sao chép thành công đối với đầu vào thực sự đã dùng. Nó chưa chứng minh đầu vào đó là ảnh nghiệp vụ yêu cầu; C16_REF nạp xong vẫn không đáp ứng C17_REF.

**Câu 3.** Mã snapshot là nhãn của từng bảng, không phải bằng chứng giao dịch xuyên bảng. Phải có manifest và cách xác nhận tương thích được chấp nhận; bài không giả định Datasphere tự bảo đảm snapshot chung cho cả flow.

**Câu 4.** Không. Left join giữ dòng fact nhưng reference vẫn thiếu và thuộc tính có thể chưa xác định; phải giữ cảnh báo liên kết không giải được, khóa bị ảnh hưởng và HOLD theo hợp đồng bắt buộc của bài. Không tự gán một phân khúc để làm mất cảnh báo.

**Câu 5.** Quan sát là thông điệp tại đúng run/object/partition; giả thuyết giải thích điều có thể xảy ra; nguyên nhân gốc cần bằng chứng độc lập và xác nhận của bên chịu trách nhiệm. Từ một chữ timeout không suy ra được chắc chắn lỗi mạng hay mất dữ liệu vĩnh viễn.

**Câu 6.** Thiếu metric là thiếu bằng chứng, không phải quan sát số lượng bằng 0. Ghi chưa quan sát/chưa đủ bằng chứng và tìm kiểm soát thay thế được chấp nhận trong phạm vi quyền; không dùng giá trị tự điền để qua cổng.

**Câu 7.** Không. Quyền đọc, thao tác và chia sẻ là các phạm vi khác nhau. Chỉ lấy phần cần thiết, lược bỏ dữ liệu nhạy cảm và chuyển tới người đã được phép; thiếu quyền thì nhờ chủ sở hữu xác minh, không mở rộng hay dùng đường vòng.

**Câu 8.** Không. Giá trị đó chỉ xác nhận các mảng và metadata tổng hợp vượt bộ kiểm tra cục bộ. Nó không chạy SAP, không kiểm runtime thật, không tạo phê duyệt và không gửi lệnh công bố; cần bằng chứng thực tế và đúng thẩm quyền cho những kết luận đó.

</details>

## Checklist nghiệm thu

- [ ] Tôi chỉ rõ flow, space, run, loại nạp và thời điểm quan sát.
- [ ] Tôi không trộn OBS_1 với OBS_2 hay ghép thông điệp của một run cũ.
- [ ] Tôi liệt kê đủ sáu object, không chỉ object đang đỏ.
- [ ] Tôi phân biệt bảng fact, đầu chứng từ và tham chiếu.
- [ ] Tôi ghi ảnh nguồn yêu cầu và ảnh thực sự dùng cho từng bảng.
- [ ] Tôi so phạm vi, tính duy nhất, tập khóa hai chiều và giá trị.
- [ ] Tôi tách VND và USD, kiểm tra nguyên tệ trước phép quy đổi.
- [ ] Tôi giải thích được phần thiếu tại I và phần mất thêm khi join C.
- [ ] Tôi không coi nhãn hoàn tất của C là bằng chứng đúng cohort.
- [ ] Tôi không suy ra nguyên nhân gốc từ một thông điệp timeout.
- [ ] Tôi không đề nghị retry rộng khi chưa cần và không xem restart là tiếp tục phần dở.
- [ ] Tôi giữ cổng chứng nhận, nêu điều kiện kiểm tra lại và tôn trọng quyền truy cập.

## Tài liệu tham khảo

Các nguồn SAP chính thức dưới đây được mở và đối chiếu ngày **17/12/2026**, dùng để xác nhận thuật ngữ, cấp giám sát và sự khác nhau giữa các hành động. Fixture, manifest C17, số tiền, log `SIM_*`, oracle và cổng chứng nhận là thiết kế học tập của bài, không phải mẫu log hoặc tính năng sản phẩm được SAP cam kết.

- [Statuses and Substatuses for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/statuses-and-substatuses-for-replication-flows-fafc1e2.md): trạng thái tổng hợp và trạng thái đối tượng.
- [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): màn hình chi tiết lần chạy và bằng chứng giám sát.
- [Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md): metric theo object, partition và bộ đếm.
- [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): phân biệt hành động cấp run/object và điều kiện hỗ trợ.
- [Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md): hành vi tiếp tục sau một số gián đoạn kỹ thuật.

Tên menu và khả năng thao tác có thể phụ thuộc phiên bản, cài đặt và quyền của tenant. Khi áp dụng ngoài bài học, kiểm tra tài liệu hiện hành và quy trình của tổ chức trước khi người có quyền thực hiện thay đổi.
