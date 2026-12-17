# Thực hành truy sai lệch báo cáo đến mapping, hierarchy, dữ liệu trùng, kỳ chưa chốt hoặc số liệu chưa cập nhật

## 1. Bối cảnh: báo cáo tổng đúng vẫn có thể sai nghiêm trọng

Giả sử báo cáo phân tích doanh thu trên SAP hiển thị **120 triệu đồng**, đúng bằng tổng đã được bộ phận kế toán xác nhận. Người dùng tưởng rằng dữ liệu đã hoàn chỉnh. Tuy nhiên, khi đi sâu theo công ty, báo cáo chỉ có doanh thu **120 triệu của công ty A** và **không có dòng nào của công ty B**. Trong sổ nguồn, A thực ra có một hóa đơn **+120 triệu** và bút toán đảo **−120 triệu**, nên tổng ròng bằng **0**; B mới là công ty thực sự có doanh thu ròng **120 triệu**.

Đây là ví dụ điển hình về **sai lệch bị che bởi phép cộng tổng**. Một dashboard có thể khớp grand total nhưng vẫn sai theo dimension, bị thiếu dòng, trùng dữ liệu, gắn sai hierarchy, dùng kỳ chưa chốt hoặc đơn giản là chưa nhận được đợt cập nhật cuối cùng. Hệ thống còn có thể hiển thị các số khác nhau cho từng người dùng vì chính sách phân quyền.

Bài thuộc chương **Phân tích và kế hoạch** của **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là **truy một số liệu báo cáo ngược về định nghĩa chỉ tiêu, bộ lọc, mô hình phân tích, mapping tổ chức, nguồn chứng từ và nhật ký cập nhật** thay vì sửa số trên dashboard.

Sau bài này, người học có thể:

1. Định nghĩa một **reconciliation contract** đủ chặt về nguồn, sổ, kỳ, ngày hạch toán, tiền tệ, dấu, khóa dòng, dimension và mốc dữ liệu.
2. Nhận diện năm nhóm nghi vấn: **mapping**, **hierarchy**, **dữ liệu trùng**, **kỳ/cutoff chưa phù hợp** và **dữ liệu chưa cập nhật**.
3. Giải thích tại sao kiểm tra **tổng ròng** chưa đủ; cần đối chiếu **theo công ty, số dòng, khóa chứng từ, số dương, số âm và bản đảo**.
4. Thiết kế phục hồi **incremental loads L2/L3** mà không bỏ dòng âm hoặc nạp trùng, có kiểm soát checkpoint.
5. Kiểm tra **phân quyền chi tiết và tổng hợp** trên **kết nối báo cáo thực tế**, không suy diễn từ tài khoản quản trị.
6. Lập hồ sơ nghiệm thu, drill-back và phân công trách nhiệm từ nghiệp vụ tới phát triển, phân tích và vận hành.

**Phạm vi kỹ thuật:** Các hệ thống có thể dùng SAP S/4HANA Embedded Analytics, các CDS views/analytical queries được phát hành, SAP Analytics Cloud (SAC), SAP BW hoặc mô hình tích hợp được doanh nghiệp chọn. Tên ứng dụng, nguồn dữ liệu và cách cập nhật phụ thuộc release và kiến trúc. Bài sử dụng **logic kiểm chứng chung**; không mặc định một báo cáo cụ thể truy vấn trực tiếp bảng kế toán hoặc có cơ chế delta giống mọi SAP khác.

## 2. Năm nhóm nguyên nhân không được đánh đồng

| Nhóm nghi vấn | Biểu hiện thường gặp | Phép kiểm có tính phân biệt | Hướng xử lý đúng tầng |
|---|---|---|---|
| **Mapping dữ liệu** | Dòng nguồn tồn tại nhưng gắn sai mã công ty, G/L, FS item, loại doanh thu hoặc dấu | So khóa nguồn → transformation → model dimension; kiểm tra business keys và quy tắc phiên bản | Sửa ánh xạ có phê duyệt, xử lý lại các dòng bị ảnh hưởng, đối soát lại |
| **Hierarchy / cơ cấu tổ chức** | Tổng của một nhóm sai, một đơn vị bị bỏ sót hoặc đếm ở hai nhánh | Kiểm tra node, parent-child, hiệu lực hierarchy, member assignment và filter | Sửa hierarchy hoặc phạm vi truy vấn, giữ bằng chứng version/effective date |
| **Dữ liệu trùng (duplicate)** | Tổng bị thổi phồng hoặc số dòng dư trong khi net có thể tình cờ đúng | Đếm khóa trùng tại từng lớp, kiểm tra join cardinality và reprocessing | Dedupe theo business key, sửa join/merge, chứng minh chạy lại không sinh trùng |
| **Kỳ chưa chốt / cutoff không tương thích** | Cùng một kỳ nhưng kết quả biến động sau khi báo cáo được chụp; khác giữa ngày hóa đơn và ngày hạch toán | So fiscal year/period, ledger, posting date, snapshot time, late postings và closing status | Chốt nguồn/cutoff theo quy trình, công bố rõ trạng thái sơ bộ và chụp lại |
| **Dữ liệu chưa cập nhật (stale/incomplete)** | Một vài lượt nạp bị lỗi, bỏ qua hoặc chưa tới báo cáo; tổng vẫn có thể khớp | Job/queue/run logs, watermark/checkpoint, số dòng source–staging–target và freshness | Khôi phục đúng phạm vi chưa xử lý, validate, chỉ sau đó advance checkpoint |

**Không nên kết luận theo một triệu chứng duy nhất.** Một record không xuất hiện có thể do **mapping lỗi**, **filter hierarchy**, **quyền xem**, **trạng thái chưa cập nhật** hoặc bản ghi đã nằm ngoài ngày báo cáo. Do vậy, việc phân tích phải ghi cả **giả thuyết**, **bằng chứng xác nhận hoặc loại trừ** và **tầng phát hiện lỗi**.

### 2.1. Phân biệt sai số và sai phạm vi

Một báo cáo có thể sai:

- **Giá trị:** số tiền của dòng bị đổi dấu, đổi tiền tệ, nhân do join.
- **Phân bổ:** tổng đúng nhưng nằm ở **sai công ty**, cost center, product, profit center hoặc hierarchy node.
- **Độ bao phủ:** chỉ có một phần dòng nguồn, dù tổng trùng khớp do các dòng bù trừ.
- **Thời gian:** dữ liệu thuộc kỳ khác hoặc chưa bao gồm những posting hợp lệ trước cutoff.
- **Truy cập:** người dùng nhìn thấy thiếu hoặc thừa dimension so với chính sách quyền, kể cả ở **grand total**.

Mỗi loại sai lệch cần **bằng chứng khác nhau**. Không coi việc tổng cộng bằng nhau là xác nhận đầy đủ cho cả năm.

## 3. Định nghĩa hợp đồng đối soát trước khi mở dashboard

Không thể xác định số đúng nếu chưa định nghĩa **nguồn kiểm soát** và **chỉ tiêu mẫu**.

| Thuộc tính của hợp đồng | Cần cố định | Tại sao quan trọng |
|---|---|---|
| **Hệ thống nguồn** | System ID, client/tenant và dataset được Finance phê duyệt | Hai hệ thống có thể có tài liệu giống số nhưng khác trạng thái |
| **Company code** | Tập công ty được phép tổng hợp và mã nguồn → mã báo cáo | Tránh đổi A thành B hoặc bỏ một công ty khỏi hierarchy |
| **Ledger** | Ví dụ **0L** nếu dùng trong bài toán | Không cộng nhiều ledger hoặc so local/group ledger lẫn nhau |
| **Fiscal year/period** | Ví dụ **06/2026** | Khoảng kỳ rõ, không mặc định theo lịch hóa đơn |
| **Ngày xác định chỉ tiêu** | **Posting date** trong bài này | Khác invoice date, clearing date, creation timestamp |
| **Currency và đơn vị** | **VND**, đơn vị báo cáo **triệu đồng** | Tránh so VND nguyên đồng với triệu đồng hoặc trộn FX |
| **Dấu** | Giá trị **đã có dấu** của dòng doanh thu, bao gồm reversal âm | Không tự loại dòng đảo, không lấy trị tuyệt đối |
| **Khóa duy nhất** | System + company code + fiscal year + accounting document + line | Xác định missing/duplicate và nạp bù an toàn |
| **Thời điểm đối chiếu** | Cutoff/snapshot có múi giờ, phạm vi dữ liệu đã post | Tránh số nguồn và đích của hai thời điểm khác nhau |
| **Tình trạng nạp** | Run IDs, từng khoảng, số nhận, số loại, số post, trạng thái checkpoint | Không gọi dữ liệu “mới nhất” khi tác vụ bị dừng |
| **Quyền** | Scope người dùng ở row, aggregate, filter, drill và export | Một số tổng đúng không chứng minh quyền xem đúng |

**Reconciliation contract** là văn bản thiết kế kiểm thử, không phải một đối tượng tiêu chuẩn SAP. Người phụ trách nghiệp vụ phải ký **công thức và expected results**, nhóm kỹ thuật phải ký **khóa định danh và quy tắc transformation**, nhóm analytics phải ký **mô hình/bộ lọc** và operations phải xác minh **mốc dữ liệu**.

### 3.1. Công thức bắt buộc có dấu

Trong bộ dữ liệu ví dụ, với công ty \(c\) và cutoff \(t\):

\[
R(c,t)=\sum_{\substack{i:\;\text{Company}(i)=c\\
\text{Ledger}(i)=0L,\ \text{FiscalPeriod}(i)=06/2026\\
\text{PostingDate}(i)\ \text{thuộc kỳ}\\
\text{Posted}(i),\ \text{có mặt đến }t}}
\operatorname{SignedAmount}(i)
\]

Số tiền **đã có dấu** bao gồm dòng doanh thu gốc và dòng đảo. Tránh các biến thể sai như **chỉ lấy amount dương**, **lấy ABS(amount)** hoặc **xóa dòng gốc chỉ vì có reversal** rồi vẫn cộng dòng đảo. Nếu mục đích báo cáo khác yêu cầu **doanh thu theo kỳ hóa đơn**, cần định nghĩa bộ chỉ tiêu và dịch vụ riêng, không âm thầm thay posting-date filter của ca này.

Một kiểm tra tối thiểu cần giữ:

~~~text
Source row count            = Target distinct business-key count
Source keys                 = Target keys (hai tập bằng nhau)
Signed amount per key       = Khớp nguồn
Signed sum per company      = Khớp nguồn
Positive and negative sums  = Khớp riêng
Grand total                 = Khớp nguồn
Data freshness / cutoff     = Có evidence hoàn tất đúng mốc
User entitlement            = Đúng ở cả detail và aggregates
~~~

Nếu dùng một phép join làm phát sinh **nhiều dòng trên cùng business key**, phải xác định join cardinality đúng trước khi cộng; không dùng **DISTINCT amount** vì hai chứng từ hợp lệ có thể cùng số tiền.

## 4. Luồng truy vết từ số báo cáo trở về chứng từ

Một số doanh thu trên dashboard có thể đã đi qua nhiều lớp:

~~~mermaid
flowchart TD
    A["FI/source journal và posting date"] --> B["Nguồn CDS / API / extract được phép"]
    B --> C["Lượt trích xuất / staging / load log"]
    C --> D["Transformation: company, hierarchy, dấu, fiscal period"]
    D --> E["Analytical model / query / cache"]
    E --> F["Report filters, visualization và export"]
    F --> G["User entitlement / row-level access / aggregate policy"]
    G --> H["Kết quả người dùng thấy"]
    H --> I["Drill-back: filter → model → source keys → source docs"]
~~~

Mỗi mũi tên có thể là một điểm phát sinh sai lệch. Một số giải pháp trực tiếp (*live*) không lưu staging như mô hình trên; một số giải pháp dữ liệu nhập (*import*) lại có nhiều bước transformation và refresh. **Chọn đường kiểm tra theo kết nối thực tế**, không tự giả định cơ chế kỹ thuật.

### 4.1. Chẩn đoán theo tầng

| Điểm đo | Chỉ tiêu đối soát | Bằng chứng |
|---|---|---|
| **Sổ nguồn** | Các chứng từ đã post có khóa và signed amount đúng | Sổ 0L, company code, year, document/line và posting date |
| **Extract** | Đủ tập khóa nguồn trong window/cursor tương ứng | Request/run ID, số dòng trả về, filter được ghi |
| **Staging/landing** | Không bỏ dòng âm, không tạo trùng | Source key, payload, rejection reason, rule version |
| **Target model** | Member A/B, hierarchy, dấu và aggregation đúng | Mapping/version, số dòng và value theo công ty |
| **Query/report** | Filter date, company, ledger và calculation đúng | Query definition, prompt values, drill table |
| **Security layer** | User thấy đúng dòng và totals, không lộ dữ liệu ngoài quyền | Tests của từng role trên connected model |
| **Export/publish** | File xuất và snapshot đã công bố trùng kết quả được duyệt | File evidence, run time, watermark, sign-off |

Một lỗi báo cáo **không tự động là lỗi FI posting**. Khi sổ nguồn đã có dữ liệu đúng mà analytics chỉ hiển thị một dòng, trước tiên cần kiểm tra extract, filter, mapping và refresh. Không tạo thêm journal FI chỉ để làm dashboard đạt con số mong muốn.

## 5. Tình huống thực hành DT-06: tổng khớp nhưng sai theo từng công ty

### 5.1. Phạm vi kiểm thử được giao

**PRACTICE_CONTEXT_ID: doanh-thu**

**DT-06 · Tổng doanh thu khớp nhưng sai theo từng công ty**

Nguồn kiểm soát là hệ thống **S1**, **kỳ 06/2026**, **sổ 0L**, **múi giờ Việt Nam**; tất cả giá trị trong ví dụ dùng **triệu đồng VND**. Tất cả các dòng dưới đây **đã ghi sổ**. Không có thuế hoặc chuyển đổi tỷ giá. Giá trị **đã mang dấu**, bao gồm bản đảo âm. Khóa duy nhất gồm:

~~~text
(System = S1,
 Company code,
 Fiscal year = 2026,
 Accounting document number,
 Line item)
~~~

Chỉ tiêu báo cáo là **tổng có dấu các dòng doanh thu theo ngày hạch toán**, tại mốc đối chiếu **18:00 ngày 30/06/2026** theo giờ Việt Nam. **Không lọc bỏ riêng hóa đơn gốc nếu đã giữ cả dòng gốc và dòng đảo**. Thời gian các lượt nạp bên dưới là **nhật ký thử nghiệm DT-06**, **không phải đặc tả cơ chế delta của SAP nguồn thực tế**.

### 5.2. Bốn dòng nguồn

| Công ty | Chứng từ/dòng | Giờ ghi sổ 30/06/2026 | Tham chiếu | Giá trị (triệu đồng) | Lượt dự kiến |
|---|---|---|---|---:|---|
| **A** | **61001/10** | **16:20** | INV-A | **+120** | **L1** |
| **A** | **61002/10** | **17:15** | Đảo INV-A | **−120** | **L2** |
| **B** | **62001/10** | **17:40** | INV-B | **+75** | **L3** |
| **B** | **62002/10** | **17:50** | INV-B2 | **+45** | **L3** |

Số liệu nguồn đúng:

~~~text
Company A:  +120 - 120       =   0 triệu đồng; 2 dòng
Company B:   +75 + 45        = 120 triệu đồng; 2 dòng
Tổng nguồn: +120 - 120 +75+45 = 120 triệu đồng; 4 dòng
Tổng giá trị dương: 120+75+45 = +240 triệu đồng
Tổng giá trị âm:             = -120 triệu đồng
Tổng ròng: +240 + (-120)     = +120 triệu đồng
~~~

Quan trọng: A có **2 dòng đối ứng tổng về 0**, không phải “không có giao dịch”; B có **2 dòng thực**, tổng 120. Phải giữ cả **số dòng** lẫn **tổng ròng**.

### 5.3. Nhật ký các lượt nạp và lỗi thực tế

| Lượt | Khoảng thời gian theo nhật ký thử | Dòng thuộc lượt | Tình trạng trước sửa |
|---|---|---|---|
| **L1** | Chốt **đến hết 17:00** | A 61001/10 lúc 16:20 | **Đã nạp** dòng +120 |
| **L2** | **Sau 17:00 đến hết 17:30** | A 61002/10 lúc 17:15 | Đọc nhưng **loại nhầm dòng âm** vì quy tắc lọc dấu âm |
| **L3** | **Sau 17:30 đến hết 18:00** | B 62001/10 lúc 17:40 và B 62002/10 lúc 17:50 | **Bị bỏ qua** vì tác vụ dừng |

Đích **trước sửa chỉ có** khóa **(S1,A,2026,61001,10)** với **+120**. Đây là một tình huống **có cả lỗi quy tắc lọc** ở L2 và **lỗi vận hành/cập nhật chưa đầy đủ** ở L3. Không thể kết luận chỉ có mapping hoặc hierarchy bị sai khi nhật ký và tập khóa chứng minh các dòng chưa từng tới đích.

### 5.4. Phân tích sai lệch ban đầu

| Phạm vi | Số dòng nguồn | Giá trị nguồn (triệu) | Đích trước sửa (triệu) | Đích trừ nguồn (triệu) | Đích sau nạp bù (triệu) |
|---|---:|---:|---:|---:|---:|
| **A** | **2** | **0** | **120** | **+120** | **0** |
| **B** | **2** | **120** | **0** | **−120** | **120** |
| **Tổng** | **4** | **120** | **120** | **0** | **120** |

Đặt **D(c) = Target(c) − Source(c)**:

~~~text
D(A)    = +120 - 0   = +120
D(B)    = 0 - 120    = -120
D(Total)= +120 - 120 = 0
~~~

Hai sai lệch **+120 và −120 triệt tiêu** ở tổng. Vì vậy **D(Total)=0 không đủ điều kiện nghiệm thu**; cần kiểm tra **D(A)=0, D(B)=0**, số dòng và tập khóa theo phạm vi.

### 5.5. Ba ảnh chụp dữ liệu tại các mốc xử lý

| Trạng thái dữ liệu đích | Khóa đang có | A (triệu) | B (triệu) | Tổng (triệu) | Số dòng | Nghiệm thu? |
|---|---|---:|---:|---:|---:|---|
| **Trước sửa** | Chỉ A 61001/10 | **120** | **0** | **120** | **1** | **FAIL** |
| **Chỉ sửa L2** | A 61001/10 và A 61002/10 | **0** | **0** | **0** | **2** | **FAIL** |
| **Sau khôi phục L2 và L3** | Cả bốn khóa riêng biệt | **0** | **120** | **120** | **4** | **PASS về dữ liệu**, còn cần kiểm thử quyền/báo cáo |

Đặc biệt, nếu **chỉ sửa L2**, tổng đích **tạm thời thành 0**, không phải số nghiệm thu 120; **không được phát hành** ở trạng thái này. Sau L3, tổng dương **+240**, tổng âm **−120** và tổng ròng **120** mới phù hợp nguồn.

## 6. Làm sao phân biệt mapping, hierarchy với thiếu dữ liệu thật?

DT-06 đã có dấu vết cụ thể về **L2 bị lọc âm** và **L3 không chạy**. Tuy nhiên người kiểm thử vẫn cần rà thêm mapping và hierarchy, bởi sửa nạp chưa đủ nếu dòng vào đúng staging nhưng xuất hiện sai ở dashboard.

### 6.1. Kiểm tra mapping từng khóa

Với mỗi dòng, lập dấu vết:

| Source key | Source company | Target company/member mong đợi | Signed amount |
|---|---|---|---:|
| S1/A/2026/61001/10 | A | A | +120 |
| S1/A/2026/61002/10 | A | A | −120 |
| S1/B/2026/62001/10 | B | B | +75 |
| S1/B/2026/62002/10 | B | B | +45 |

Sau khi các dòng đã nạp, so **source company** và **mapped reporting company** theo **phiên bản transformation**. Nếu dòng B bị gắn vào A, đó là **mapping error**; nếu dòng B có ở model với member B nhưng bị loại khỏi báo cáo do node/filter, nghi vấn thuộc **hierarchy hoặc report filter**.

**Không gộp hai phép kiểm:** “target có 4 khóa” chỉ chứng minh có đủ bốn business keys; còn phải kiểm chứng **từng khóa có amount, company, kỳ và ledger đúng**. Một hệ thống có thể có đủ bốn khóa nhưng gắn sai company và vẫn cho tổng toàn cục đúng.

### 6.2. Kiểm tra hierarchy tại ngày hiệu lực

Giả sử một hierarchy minh họa có node **TOTAL = A + B**. Chỉ khi cả A và B đều thuộc node đúng phiên bản hiệu lực, không duplicate membership trong tập tính toán và không có filter khác, số của TOTAL mới phải bằng A+B.

| Điều kiểm | Câu hỏi | Bằng chứng |
|---|---|---|
| Parent–child | A, B có đều nằm dưới TOTAL ở đúng hierarchy version? | Hierarchy export, hierarchy ID, effective date |
| Duplicate membership | Có một công ty bị cộng hai lần qua hai nhánh không? | Member/leaf listing và aggregation result |
| Filter | Query có lọc A hoặc B dù màn hình ghi TOTAL? | Query/story filters, prompts, restrictions |
| Mapping membership | Code nguồn A/B có chuyển đúng sang member trong model không? | Source-to-target dimension mapping |
| Drilldown | TOTAL 120 có thể mở xuống A=0, B=120 không? | Hierarchical drill và leaf-level table |

**Kiểm tra phản chứng:** nếu báo cáo TOTAL có 120 và leaf A=120, B=0, trong khi source A=0, B=120, trước tiên kiểm tra **row-level source coverage**. Chỉ sửa hierarchy khi có bằng chứng hierarchy thực sự sai; không dùng reparent để che ba dòng bị thiếu trong DT-06.

### 6.3. Cẩn trọng với aggregation tùy loại chỉ tiêu

Doanh thu ký tên trong ví dụ là **chỉ tiêu cộng được** theo công ty tại cùng currency/ledger/kỳ. Nhưng tỷ suất lợi nhuận, tỷ lệ chuyển đổi, tỷ giá hoặc số lượng distinct customers **không thể cộng leaf totals đơn giản**. Trước khi áp một phép so tổng, phải xác định **additive/semi-additive/non-additive measure** và aggregation rule đã được Finance duyệt.

## 7. Bản đảo âm: không lọc và không nhân khi nối với hóa đơn gốc

Hai dòng của A là:

~~~text
Original: S1 / A / 2026 / 61001 / 10 = +120, reference INV-A
Reversal: S1 / A / 2026 / 61002 / 10 = -120, reference đảo INV-A
Net A = 0, nhưng distinct keys = 2
~~~

Phần “đảo INV-A” là **tham chiếu nghiệp vụ**, không phải lý do gộp hai dòng thành một business key. Mỗi accounting document/line đã post là một dòng độc lập cho mục tiêu kiểm tra DT-06.

### 7.1. Những quy tắc gây sai

| Quy tắc sai | Hậu quả |
|---|---|
| Filter **signed amount > 0** | Loại 61002/10 của A, khiến A tăng giả +120 |
| Lấy **ABS(amount)** | Bản đảo −120 thành +120, doanh thu A bị thổi phồng |
| Loại riêng **hóa đơn gốc** sau khi đã cộng bản đảo | Chỉ còn −120 của A, làm sai số ròng |
| Join chứng từ gốc với bản đảo theo reference thiếu khóa/cardi­nality | Có nguy cơ nhân bản dòng hoặc gắn sai đối ứng |
| Chỉ giữ bản ghi mới nhất theo invoice reference | Mất một trong hai chứng từ có khóa khác nhau |
| Dùng **document number** đơn lẻ làm khóa | Dễ va chạm khi khác company, fiscal year, system hoặc item |

Phương pháp đúng trong phạm vi đã cho: **giữ bốn dòng signed amounts** và để phép cộng có dấu tạo ra kết quả. Nếu báo cáo kinh doanh cần một khái niệm “hóa đơn còn hiệu lực” khác, phải xây **metric và bộ lọc riêng** có thẩm quyền, không âm thầm thay định nghĩa doanh thu ghi sổ của DT-06.

### 7.2. Kiểm soát join cardinality

Nếu một invoice gốc có nhiều loại tài liệu liên quan, join **1–N** có thể nhân dòng bản đảo hoặc dòng gốc. Cần xác định **grain** là **một accounting line theo business key**, sau đó:

1. Đếm dòng trước và sau mỗi join; phát hiện khóa xuất hiện nhiều lần.
2. Kiểm tra quan hệ tham chiếu được join **để bổ sung thuộc tính**, không thay thế khóa accounting line.
3. Nếu cần join nhiều bản ghi, có quy tắc chọn/aggregate về đúng grain trước khi nối.
4. Không dùng **SUM(DISTINCT amount)**: hai dòng B +75 và +45 là hai chứng từ riêng; trong dữ liệu khác hai chứng từ có cùng amount vẫn là hai sự kiện hợp lệ.

## 8. Phục hồi L2/L3 và bảo đảm nạp lại không sinh trùng

### 8.1. Xác định chính xác ba dòng thiếu

Tại mốc 18:00:

~~~text
SOURCE KEYS:
  (S1,A,2026,61001,10)
  (S1,A,2026,61002,10)
  (S1,B,2026,62001,10)
  (S1,B,2026,62002,10)

TARGET KEYS BEFORE FIX:
  (S1,A,2026,61001,10)

SOURCE MINUS TARGET:
  (S1,A,2026,61002,10)  -120   [L2]
  (S1,B,2026,62001,10)   +75   [L3]
  (S1,B,2026,62002,10)   +45   [L3]
~~~

**Nạp bù đúng ba dòng thiếu**, không nạp lại một bản sao của 61001/10 đang có ở đích. Trước khi chạy, lưu ảnh chụp source/cutoff, danh sách missing keys, **phiên bản quy tắc** đã sửa và trạng thái từng lượt theo nhật ký.

### 8.2. Các bước xử lý an toàn

1. **Khoanh dừng công bố:** gắn trạng thái dữ liệu báo cáo là **chưa đủ đến 18:00**, chặn lịch công bố tự động hoặc ghi rõ nó chưa được phê duyệt; không gọi “Fresh” khi L3 bị bỏ qua.
2. **Đóng băng bằng chứng:** lưu run IDs của L1/L2/L3, thời gian thực thi, window, source count, actual loaded count, rejected count, payload keys và filter rule version.
3. **Sửa điều kiện L2:** loại bỏ việc lọc dòng doanh thu chỉ vì **amount âm**; thử trên original + reversal và kiểm tra cả hai signed amounts.
4. **Khôi phục L2:** dùng cơ chế nguồn/đích thực sự hỗ trợ để đọc đúng khoảng **sau 17:00 đến hết 17:30**, post **một dòng −120** còn thiếu; giữ L1 nguyên vẹn.
5. **Khôi phục L3:** xử lý đúng khoảng **sau 17:30 đến hết 18:00**, nạp **hai dòng +75, +45** của B.
6. **Đối chiếu riêng từng lượt:** L2 sau sửa có **1 dòng được bổ sung**; L3 có **2 dòng được bổ sung**, không duplicate, không bị từ chối.
7. **Đối chiếu toàn bộ:** đúng **4 distinct keys**, A **0**, B **120**, gross positive **+240**, gross negative **−120**, net **120**, không lệch số dòng theo công ty.
8. **Chạy lại cùng phạm vi (idempotency test):** số dòng và từng số dư **không đổi**; nếu có duplicate phát sinh, chưa đạt nghiệm thu.
9. **Chỉ sau khi xác minh đủ L2 và L3**, ghi **checkpoint/watermark hoàn tất** theo cơ chế thực tế và mở lại publication có người phê duyệt.

**Lưu ý về thời gian:** Khoảng L1/L2/L3 được cho dưới dạng **nhật ký thử**, không thay thế đặc tả delta của một CDS/API hoặc sự kiện SAP ngoài thực tế. Hệ thống có thể theo **change timestamp, ODQ/delta token, event key, batch run ID** hoặc cơ chế khác. Người phát triển và vận hành phải chọn phương án khôi phục **được nguồn hỗ trợ**, tránh áp hardcoded “trên 17:30” vào mọi nguồn.

### 8.3. Quy tắc nhập/merge minh họa

Ý tưởng xử lý tập dòng có thể mô tả:

~~~text
For each source accounting line within approved source snapshot:
    key = (system, company, fiscal_year, document, line)
    preserve signed_amount as source

    if target does not contain key:
        insert key + company + posting_date + ledger + signed_amount
    else:
        compare payload/version; do not insert a second row

Validate source keys == target keys, dimensions and amounts by key.
Advance confirmed checkpoint only after validation and sign-off.
~~~

Đây là **pseudocode về nguyên tắc idempotency**, không phải mã để chạy trực tiếp trong SAP hoặc hướng dẫn tự cập nhật bảng dữ liệu. Khi nguồn cho phép correction/update của một business key đã có, cần **chính sách CDC/merge và versioning** tương ứng; không khẳng định mọi trùng khóa đều chỉ được bỏ qua mà không đối chiếu payload.

### 8.4. Bảng nhật ký kiểm soát từng lượt

| Lượt | Source rows expected | Actual loaded trước sửa | Actual bổ sung sau sửa | Tổng keys tích lũy | Kiểm soát |
|---|---:|---:|---:|---:|---|
| **L1** | 1 | **1** | **0** | **1** trước khi nạp bù | Giữ dòng +120, không nạp trùng |
| **L2** | 1 | **0** (bị lọc âm) | **1** (−120) | **2** sau L2 | Confirm rule version và dòng âm |
| **L3** | 2 | **0** (task dừng) | **2** (+75, +45) | **4** sau L3 | Confirm completed run, 2 distinct keys |
| **Tổng** | **4** | **1** | **3** | **4** | Bằng cả keys và amounts |

Không tính “bốn” bằng cách cộng mọi dòng từng được **đọc** trong logs nếu một dòng bị loại ở transformation. Cần giữ riêng **source seen**, **accepted**, **rejected**, **committed** và **distinct target keys**.

## 9. Kiểm soát duplicate: tổng đúng vẫn không chứng minh khóa đúng

Sau khi nạp đúng bốn dòng, chạy lại toàn bộ phạm vi nhằm kiểm tra **idempotency**:

~~~text
Before rerun: 4 distinct keys, 4 rows, A=0, B=120, Total=120
After rerun:  4 distinct keys, 4 rows, A=0, B=120, Total=120
Duplicate key count = 0
~~~

Giả sử một phép thử độc lập **vô tình nhân đôi cả hai dòng của A**. Khi đó A vẫn có tổng **+120 −120 +120 −120 = 0**, B vẫn 120, grand total vẫn 120, nhưng có **6 dòng thay vì 4**. Đây là minh họa về **phép kiểm count/key**, **không phải dữ kiện thực tế của DT-06**. Phải phát hiện:

- Số dòng **6** khác nguồn **4**.
- Hai business keys của A có **frequency = 2**, không còn duy nhất.
- Nhân bản phát sinh tại load/reprocess hoặc join báo cáo, cần xác định tầng.

Một số hệ thống dùng quan hệ 1–N ở layer visual/query khiến row count của nguồn đúng nhưng **visual total sai**. Khi đó cần đối chiếu **tại mỗi tầng**, không xóa bản ghi nguồn hoặc chỉnh sổ FI.

### 9.1. Những phép kiểm theo business key

| Phép kiểm | PASS khi |
|---|---|
| **Primary business key coverage** | Mọi khóa nguồn trong snapshot đúng phạm vi đều xuất hiện đúng một lần ở đích được tính toán |
| **Duplicate frequency** | Mỗi business key có đúng một dòng ở grain mục tiêu |
| **Amount equality** | Signed amount ở đích đúng bằng nguồn cho từng khóa |
| **Dimension equality** | Company, ledger, fiscal year/period, posting date đúng |
| **Reference integrity** | Reference của bản đảo vẫn là thuộc tính, không làm mất một khóa đã post |
| **Repeatability** | Nạp/chạy lại cùng snapshot không đổi count, amounts, mapping và report totals |

## 10. Kỳ chưa chốt, posting date và tính mới của số liệu

DT-06 quy định rõ **06/2026**, **sổ 0L**, **posting date** và cutoff **18:00 ngày 30/06/2026**. Điều này **không tự chứng minh kỳ kế toán 06/2026 đã khóa chính thức**. Cần phân biệt:

- **Fiscal period:** tháng/năm dùng để gom chứng từ theo quy tắc sổ và ngày hạch toán.
- **Period closing status:** nghiệp vụ FI/MM đã đóng/mở kỳ và còn cho phép backposting không.
- **Data snapshot/cutoff:** tập chứng từ nguồn mà người kiểm thử có quyền so và muốn đưa vào báo cáo tại thời điểm đó.
- **Data freshness/watermark:** lần nạp nào đã hoàn tất và được đối soát thành công.
- **Publication status:** báo cáo nào được quyền công bố với nhãn “đã chốt” cho người xem.

Nếu kỳ vẫn mở và có bút toán ghi lùi posting date ngày 30/06 **sau mốc 18:00**, việc so nguồn mới với đích tại snapshot cũ có thể phát sinh chênh mới. Không nên gắn nhãn **lỗi mapping** khi dữ liệu thực tế khác thời điểm. Cần lấy snapshot nhất quán hoặc thiết kế quy trình bổ sung delta theo chính sách.

### 10.1. Phân biệt hai câu hỏi khác nhau

| Câu hỏi | Cách xử lý |
|---|---|
| **Báo cáo tại mốc 18:00 đã chứa đủ bốn dòng đã post trước mốc đó chưa?** | Đây là câu hỏi của DT-06: so bốn khóa và ba lượt L1/L2/L3 |
| **Báo cáo cuối cùng sau khi kỳ 06/2026 được đóng có thêm chứng từ điều chỉnh nào không?** | Cần một mốc/snapshot và hợp đồng đối soát khác sau close, không trộn với DT-06 |

**Không đổi ngày cơ sở của chỉ tiêu sang invoice date** để giải thích ca thiếu L3; bộ dịch vụ so kỳ hóa đơn với kỳ nghiệm thu được thiết kế riêng. Trong cùng một report có thể có **posting date**, **document date**, **invoice date**, **clearing date**, **load timestamp**; chúng phục vụ các mục tiêu khác nhau và phải được gắn nhãn rõ.

### 10.2. Quy tắc về checkpoint

Một trạng thái như **“last successful update = 18:00”** chỉ hợp lệ sau khi:

1. Đã nhận và xử lý mọi phần dữ liệu đến cutoff theo cơ chế delta đã thiết kế.
2. Không còn batch/queue critical đang chờ hoặc thất bại.
3. Số dòng, key coverage và signed aggregates đều khớp nguồn.
4. Các lỗi mapping/hierarchy/permission ảnh hưởng phát hành đã được giải quyết hoặc chặn theo policy.
5. Có log/approval và thời gian sign-off.

Ở DT-06, **trước sửa chỉ có L1**, không được ghi checkpoint như thể **L2/L3 đã hoàn tất**. Sau khi chỉ sửa L2 cũng **không được nâng checkpoint lên 18:00** hoặc phát hành báo cáo, dù process đang chạy bình thường.

## 11. Phân quyền: số tổng khác với quyền xem công ty

DT-06 có bốn người dùng thử cần nghiệm thu:

| User | Phạm vi được phép | Chi tiết kỳ vọng sau sửa | Tổng kỳ vọng (triệu đồng) |
|---|---|---|---:|
| **U-A** | Chỉ công ty **A** | **2 dòng**: +120 và −120 | **0** |
| **U-B** | Chỉ công ty **B** | **2 dòng**: +75 và +45 | **120** |
| **U-AB** | Công ty **A + B** | **4 dòng**: +120, −120, +75, +45 | **120** |
| **U-0** | Không được xem dữ liệu | **Không có quyền xem chi tiết hoặc tổng hợp** | **Không hiển thị kết quả** |

**Phân biệt rất quan trọng:**

- **U-A sau sửa có 2 dòng, tổng 0**: đã có dữ liệu hợp lệ và chúng bù trừ.
- **U-B trước sửa không có dòng**: đây là **thiếu dữ liệu**, không phải một báo cáo đúng có doanh thu bằng 0.
- **U-B sau sửa có tổng 120**, nhưng **không được nhìn thấy dữ liệu A**. Tổng 120 trùng tổng U-AB là sự trùng số học, **không phải bằng chứng phân quyền A đã được cấp cho U-B**.
- **U-0** không được xem **cả aggregate lẫn chi tiết**; không hợp lệ khi chỉ ẩn bảng chi tiết nhưng vẫn lộ KPI tổng 120.

### 11.1. Ma trận kiểm thử quyền trên kết nối thực tế

| Bề mặt cần thử | U-A | U-B | U-AB | U-0 |
|---|---|---|---|---|
| **KPI/tổng doanh thu** | Chỉ tổng A = 0 | Chỉ tổng B = 120 | Tổng A+B = 120 | Không được truy xuất |
| **Drilldown chi tiết** | Chỉ 61001, 61002 của A | Chỉ 62001, 62002 của B | Cả bốn | Không được truy xuất |
| **Company filter** | Không truy xuất dữ liệu B khi chọn/ép filter B | Không truy xuất dữ liệu A khi chọn/ép filter A | Có thể chọn A/B theo quyền | Không truy xuất |
| **Export file** | Chỉ 2 dòng A | Chỉ 2 dòng B | 4 dòng | Không được xuất |
| **Drill-through tới nguồn** | Chỉ các chứng từ A được phép | Chỉ các chứng từ B được phép | Cả hai nếu được phép | Bị từ chối |

Test phải sử dụng **chính kết nối, analytical model/query, report và phương thức export** sẽ triển khai. Không dùng kết quả tài khoản admin để ký nghiệm thu quyền của U-A/U-B/U-AB. Cần thử cả **filter, search, export, direct URL, aggregate drill** theo chính sách; ẩn nút trên dashboard **không thay thế enforcement ở data/query/source layer**.

### 11.2. Phân biệt “rỗng vì không có dữ liệu” với “bị từ chối quyền”

Ở một số ứng dụng, người dùng không được cấp quyền có thể nhận error, empty visual hoặc chỉ thấy prompt giới hạn; UI có thể khác nhau. Expected result phải mô tả **không rò rỉ thông tin**, không bắt buộc mọi hệ thống hiển thị cùng một câu chữ. Cần có **security audit/authorization evidence** để phân biệt:

1. **0 rows vì nguồn/đích thực sự chưa có dòng B** (U-B trước sửa).
2. **2 rows, sum = 0** vì A có một dòng gốc và một dòng đảo (U-A sau sửa).
3. **Không được phép xem** vì user không có quyền (U-0).

Không chấp nhận một ảnh chụp tổng 0 duy nhất làm bằng chứng cho cả ba tình huống.

## 12. Từ report drill-back đến CDS, chứng từ nguồn và log nạp

Một phép drill-back nên được ghi thành **chuỗi bằng chứng**, không dừng ở biểu đồ:

### Bước 1. Chốt query và bộ lọc

Ghi tên report/story, model/query ID, version, **company selection**, period **06/2026**, ledger **0L**, currency **VND**, measure **signed revenue**, posting-date filter và thời điểm dữ liệu. Nếu là SAC import model, ghi **refresh snapshot**; nếu là live connection, ghi phạm vi truy vấn và thời điểm chạy.

### Bước 2. Truy dimension/hierarchy mapping

Kiểm tra report có sử dụng đúng **Company A/B**, company hierarchy và member mapping không. Nếu báo cáo nhóm TOTAL, thực hiện drill xuống leaf A/B và đối chiếu theo đơn vị. Bằng chứng cần cho thấy report đang dùng **hierarchy version** nào tại kỳ đó.

### Bước 3. Truy mô hình tới nguồn được phép

Xác định nguồn **CDS view/analytical query/API** được ứng dụng phép dùng, các tham số và authorization restrictions. Truy từ line ở model về **S1 + company + fiscal year + accounting document + line item**; không tìm bằng invoice reference **INV-A** đơn độc vì bản đảo cũng liên quan đến cùng tham chiếu.

Không cố truy trực tiếp bảng hệ thống hoặc dựng một CDS tùy ý khi sản phẩm yêu cầu sử dụng **released/authorized source**. Hệ thống có thể có layer BW/SAC hoặc staging trước CDS; mô hình lineage phải phản ánh thực tế.

### Bước 4. Truy từng lượt load

Tại DT-06, xem lần lượt:

- **L1:** số dòng thực nhận **1**, khóa A 61001/10.
- **L2:** dòng A 61002/10 có được đọc từ source chưa; bị **rejected bởi rule amount âm** nào; phiên bản quy tắc nào?
- **L3:** task dừng tại đâu, đã mở window chưa; inbound queue/job status và reason khiến **hai dòng B không được nạp**?

Lưu **run ID, timestamps, source/target row counts, filter version, rejected count, committed count**; không chỉ lưu dòng “job successful” cuối cùng.

### Bước 5. Truy chứng từ FI thực

Đối chiếu **posting date 30/06/2026**, **fiscal year 2026**, **ledger 0L**, **company code**, document/line và signed amounts tại nguồn được phê duyệt. Kiểm tra line A 61002/10 là một **bút toán đảo đã post** (−120) và hai dòng B đã post trước 18:00; không tạo FI journal mới để “bù” dữ liệu còn thiếu trên analytics.

### Bước 6. Đối chiếu sau remediation và công bố

Chạy nguồn và báo cáo với **cùng cutoff** rồi đối chiếu:

~~~text
Source rows: 4                 Target rows: 4
Distinct source keys: 4        Distinct target keys: 4
Missing source keys: 0         Extra target keys: 0
Duplicate keys: 0
Company A: 0                   Company B: 120
Gross positive: +240           Gross negative: -120
Net: +120
Report query / export / access: PASS theo các user được cấp quyền
Publication checkpoint: chỉ cập nhật sau sign-off
~~~

**Mốc công bố** phải đi kèm nguồn dữ liệu, người duyệt, thời gian query và phạm vi access. Nếu thiếu một phép thử quyền hoặc chưa chắc chắn checkpoint, trạng thái chỉ là **data reconciled**, chưa phải **approved for publication**.

## 13. Bảng nghiệm thu hoàn chỉnh cho DT-06

| ID kiểm soát | Phép kiểm | Tiêu chí PASS tại 18:00 |
|---|---|---|
| **ACC-01** | Nguồn xác định duy nhất | S1, ledger 0L, fiscal period 06/2026, VND, posting date, giờ Việt Nam |
| **ACC-02** | Row count theo công ty | A = **2**; B = **2**; tổng = **4** |
| **ACC-03** | Business-key coverage | Đúng 4 tổ hợp S1/company/2026/document/line, không missing/extra |
| **ACC-04** | Signed amounts | +120, −120, +75, +45 trên đúng từng khóa |
| **ACC-05** | Tổng theo công ty | A = **0**, B = **120** |
| **ACC-06** | Dương, âm, ròng | Tổng dương **+240**; tổng âm **−120**; ròng **120** |
| **ACC-07** | L1, L2, L3 | L1 = 1, L2 bổ sung 1, L3 bổ sung 2; đều có log và trạng thái hoàn tất |
| **ACC-08** | Dòng đảo | A 61001/10 và 61002/10 đều tồn tại, đúng dấu; không bị filter âm |
| **ACC-09** | Nạp lại cùng phạm vi | Giữ nguyên **4 dòng**, từng khóa và các số dư; không duplicate |
| **ACC-10** | Company mapping/hierarchy | A và B map đúng, node tổng cộng đúng, không missing/double membership |
| **ACC-11** | Query/report/filter/export | Số trong model, visual và export thống nhất; truy được nguồn |
| **ACC-12** | Quyền U-A | Chỉ A: 2 dòng, tổng 0; không xem B |
| **ACC-13** | Quyền U-B | Chỉ B: 2 dòng, tổng 120; không xem A |
| **ACC-14** | Quyền U-AB | A+B: 4 dòng, tổng 120 |
| **ACC-15** | Quyền U-0 | Không xem được detail **hoặc aggregate** |
| **ACC-16** | Publication metadata | Snapshot/cutoff, run/rule versions, query time, sign-off, checkpoint hợp lệ |

**Không điều chỉnh tiêu chí ACC-05/06 chỉ để tổng khớp.** Thứ tự chấp nhận: **đủ dữ liệu nguồn**, **đúng grain/dimensions**, **đúng measures**, **đúng quyền**, **đúng thời điểm**, rồi mới **công bố**.

### 13.1. Vì sao “đích trừ nguồn bằng 0” ở TOTAL không đủ?

Nó chỉ kiểm một phương trình:

\[
\sum_{\text{A,B}}Target-\sum_{\text{A,B}}Source=0.
\]

Trong DT-06:

\[
(+120) + (-120) = 0,
\]

với hai vế ở đây lần lượt là **sai lệch của A** và **sai lệch của B**, không phải hai dòng doanh thu trên cùng công ty. Đây là **triệt tiêu sai số giữa hai dimension**. Phép kiểm đúng cần:

\[
\forall c \in \{A,B\}: \quad Target(c)-Source(c)=0,
\]

đồng thời \(\text{Keys}_{target}=\text{Keys}_{source}\) và \(\text{Count}=4\).

## 14. Quy trình xử lý incident và phân công trách nhiệm

| Vai trò | Trách nhiệm DT-06 | Bằng chứng phải bàn giao |
|---|---|---|
| **Business Process Owner / Finance** | Ký chỉ tiêu **signed revenue theo posting date**, mốc đối chiếu và số đúng theo A/B | Công thức, giá trị nguồn A=0/B=120, scope ledger/period và sign-off |
| **Development / Data Engineering** | Cung cấp business key, xử lý bản đảo, version của filter/sign rule, cơ chế idempotency | Mapping/spec, diff 3 missing keys, rule change, rerun evidence |
| **Analytics/BI** | Kiểm tra model/query/hierarchy, drillback, filters, visualization, export và entitlement | Model/version, report tests, user-based evidence, acceptance table |
| **Operations/Integration** | Xác minh nguyên nhân L3 dừng, khôi phục L2/L3, lịch kế tiếp, retry/checkpoint và thời điểm công bố | Run logs, source–target counts, watermark/confirmation, deployment record |
| **Security/IAM** | Xác minh người dùng chỉ xem đúng công ty, cả detail và aggregate | U-A/U-B/U-AB/U-0 test results trên kết nối thực |
| **Release/Service Owner** | Chặn publication khi chưa đạt, duyệt mở lại sau tất cả kiểm soát | Go/hold decision, incident closure, communications và ownership |

**Không có sự thay thế giữa các trách nhiệm:** Finance ký số đúng không tự chứng minh rule đã nạp đủ; Developer ký idempotency không chứng minh người dùng U-0 bị chặn; Admin thấy đủ data không thay cho U-B acceptance.

### 14.1. Mẫu defect record hoàn chỉnh

~~~text
INCIDENT: DT-06-LOAD-MISSING
System/source: S1
Scope: Ledger 0L, fiscal period 06/2026, posting date 30/06/2026
Timezone: Viet Nam (UTC+07), cutoff 18:00
Metric: Signed revenue, VND million, no tax/FX
Primary key: S1 + company + fiscal year + document + line
Expected: 4 keys; A 2/0; B 2/120; gross +240/-120; net 120
Actual before: 1 key A 61001/10 +120; A=120, B=0, net=120
Detection: Global total masks company-level reconciliation failure
Evidence: L1 one row; L2 negative row filtered; L3 job stopped
Root causes: Signed-row filter rule and incomplete L3 processing
Fix: Remove invalid negative filter; supported replay L2 and L3
Retest: Add exactly three missing rows; 4 unique keys; no duplicates
Security: U-A=2/0; U-B=2/120; U-AB=4/120; U-0 denied
Release: Advance checkpoint and republish only after approvals
Owners: Finance, Development, Analytics, Operations, Security
~~~

Đây là cấu trúc **hồ sơ mẫu**, không phải một lỗi SAP được tạo sẵn hoặc bằng chứng hệ thống đã chạy thử thật. Khi xử lý production, các trường phải kèm **mã run/message/document thực, timestamp, change ID, test artifacts và approval**.

## 15. Bài thực hành độc lập cho người học

### Đề bài

Sử dụng **chính dữ liệu DT-06** ở mục 5, giả định hệ thống nguồn S1 và scope/cutoff được khóa như đã nêu. Không bổ sung doanh thu mới, không đổi định nghĩa KPI, không trộn với báo cáo theo invoice date.

1. Trước khi sửa, **grand total** có đúng không? Hãy tính chênh **target−source** cho A, B và TOTAL. Vì sao không thể ký nghiệm thu?
2. Xác định **đúng ba business keys** cần nạp bù; chỉ ra dòng nào mất do **lọc âm**, dòng nào mất do **task dừng**.
3. Nếu chỉ chạy lại L2, báo cáo có bao nhiêu dòng, tổng A/B/TOTAL bằng bao nhiêu và có thể công bố không?
4. Sau khi khôi phục L2/L3, tính **distinct key count, tổng dương, tổng âm, net**, và điều kiện để chạy lại mà không sinh dòng thứ năm.
5. Hãy phân biệt kết quả **U-A tổng 0 với 2 dòng** và **U-B trước sửa không có dòng**. Một user U-B thấy total 120 có chứng minh quyền xem A không?
6. Nêu ít nhất **hai bằng chứng riêng** để loại trừ giả thuyết hierarchy/mapping và ít nhất **hai bằng chứng** chứng minh nguyên nhân freshness/incremental load.
7. Khi nào operations được phép **advance checkpoint** và Analytics được phép phát hành lại report? Cần ai xác nhận?

<details>
<summary><strong>Đáp án tự đối chiếu DT-06</strong></summary>

**1.** Tổng đích trước sửa **120** bằng nguồn **120**, nhưng đây là **false pass**. A: **120−0=+120**; B: **0−120=−120**; TOTAL: **120−120=0**. Đích chỉ có **1/4 dòng**, sai từng công ty và thiếu bản đảo; chưa được nghiệm thu.

**2.** Ba khóa thiếu là **(S1,A,2026,61002,10)** −120 thuộc **L2**, bị loại bởi rule lọc âm; **(S1,B,2026,62001,10)** +75 và **(S1,B,2026,62002,10)** +45 thuộc **L3**, bỏ qua vì job dừng. Dòng L1 **(S1,A,2026,61001,10)** +120 đã có, không nạp lại.

**3.** Chỉ sau L2: **2 dòng A**, **0 dòng B**; A **0**, B **0**, TOTAL **0**; **FAIL** và **không công bố**. L3 chưa được phục hồi.

**4.** Sau L2/L3: **4 business keys duy nhất**, 4 dòng; A **0**, B **120**; dương **+240**, âm **−120**, net **120**. Chạy lại cùng scope vẫn đúng **4 dòng và mọi amount per key**; cần chống duplicate theo khóa đầy đủ và kiểm tra payload/version, không chỉ so net.

**5.** U-A sau sửa có **2 dòng đối ứng** và tổng 0; U-B trước sửa **0 dòng do target thiếu dữ liệu**, hai trạng thái hoàn toàn khác. U-B sau sửa có 2 dòng B tổng 120, **không được xem dòng A** dù số tổng trùng U-AB. Phải thử filters, detail, export và quyền trên kết nối thật.

**6.** Mapping/hierarchy: so **source company với target company của từng key** và so **leaf members A/B, node TOTAL, hierarchy version/filter** sau load; kiểm tra drill-back không chuyển B sang A. Freshness/load: có **L2 log loại dòng −120** theo phiên bản rule; **L3 log dừng không commit hai dòng B**; so **1 target key ban đầu** với **4 source keys**, rồi readback bốn khóa sau replay.

**7.** Chỉ advance checkpoint sau khi L2/L3 có log hoàn tất, ba dòng thiếu được commit **một lần**, count/keys/values per company đã khớp, chạy lại idempotent và quyền/report/export đạt. **Business owner/Finance** ký chỉ tiêu và số; **Development** ký key/sign; **Analytics** ký drill/filter/access; **Operations** ký nạp bù/lịch/checkpoint; **Security** ký role-level checks. Release owner theo governance xác nhận thời điểm công bố.

</details>

## 16. Checklist nghiệm thu và bàn giao

- [ ] Xác nhận **metric contract**: S1, ledger 0L, period 06/2026, VND triệu đồng, signed revenue **theo posting date**, cutoff 18:00 giờ Việt Nam.
- [ ] Không lọc bỏ riêng **hóa đơn gốc** hoặc **dòng đảo âm** khỏi chỉ tiêu DT-06; giữ business key của từng accounting line.
- [ ] Source có **4 dòng**, A **2/0**, B **2/120**, tổng **4/120**, gross positive **+240**, gross negative **−120**.
- [ ] Tập khóa đích đã được đối chiếu **per key** với nguồn, không missing/extra/duplicate.
- [ ] Không lấy **grand total trước sửa 120** làm PASS khi A sai +120 và B sai −120.
- [ ] Có evidence L1 đã nạp 1, L2 bị filter âm, L3 bị dừng và bản sửa rule có version.
- [ ] Đã nạp bù **đúng 3 dòng thiếu**, không nạp lại +120 của L1; sau L2 **chưa công bố**.
- [ ] Run replay hoàn tất và kiểm chứng **4 dòng không đổi khi chạy lại**.
- [ ] Company mapping, hierarchy version, member assignment và bộ lọc report đã được kiểm tra.
- [ ] Query/report, drillback, xuất tệp và nguồn CDS/API được phép dùng cho ra cùng kết quả.
- [ ] Đã thử **U-A, U-B, U-AB, U-0** trên kết nối thật, gồm cả chi tiết, tổng, filter và export; U-0 không lộ dữ liệu.
- [ ] Snapshot/cutoff, job IDs, source–target count, rule version, query runtime, checkpoint và người phê duyệt được lưu.
- [ ] Không trộn ca **kỳ hóa đơn** với ca **thiếu dữ liệu DT-06**; nếu có yêu cầu đó thì thiết kế metric/dịch vụ riêng.
- [ ] Chỉ mở publication khi đối soát dữ liệu, bảo mật và vận hành có đủ ký xác nhận theo governance.

**Kết luận nghiệp vụ:** Truy sai lệch báo cáo SAP phải đi từ **định nghĩa chỉ tiêu và quyền người dùng**, qua **report filter, hierarchy/mapping, nguồn dữ liệu được phép và từng lần cập nhật**, rồi mới tới **khóa chứng từ FI đã ghi sổ**. Trong DT-06, tổng 120 triệu đồng của báo cáo trước sửa **không đáng tin** vì A thừa +120 và B thiếu −120 về mặt chênh lệch, chỉ có 1 trong 4 dòng. Phương án đúng là **giữ bản đảo âm, khôi phục L2/L3, nạp bù đúng ba khóa, đối chiếu A=0 và B=120, kiểm chứng không trùng khi chạy lại, thử phân quyền từng user và chỉ công bố sau khi checkpoint được xác nhận**.
