# Kiểm thử ngoại lệ, dung sai, phê duyệt và điều kiện khóa

## 1. Vì sao kiểm thử đường đi đúng là chưa đủ?

Một chu trình mua hàng có thể chạy trơn tru khi giá mua, số lượng nhận và hóa đơn khớp nhau; nhưng điều đó **không chứng minh** hệ thống biết xử lý hóa đơn vượt dung sai, người dùng thiếu quyền phê duyệt, kỳ kế toán đã đóng hoặc vật tư chưa đủ để sản xuất. Nhiều sai lệch SAP chỉ xuất hiện ở **ngưỡng**, **trạng thái chuyển tiếp**, **trường hợp ngoại lệ** và **các đường xử lý bị cấm**.

Bài thuộc chương **Kiểm thử nghiệp vụ** của **SAP_FUNCTIONAL**. Theo phạm vi mô-đun, người học cần cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch. Vì vậy, một bài kiểm thử đạt phải chứng minh được cả **điều kiện nghiệp vụ**, **phản ứng của hệ thống**, **quyền được phép thực hiện** và **dấu vết chứng từ liên phân hệ**.

Sau bài học, bạn có thể:

1. Phân biệt **exception**, **tolerance**, **approval**, **warning**, **hard block**, **payment block** và **release/unblock**.
2. Thiết kế các test **dương tính, âm tính, biên đúng ngưỡng, ngay dưới/trên ngưỡng, chuyển trạng thái và thử truy cập trái quyền**.
3. Tạo bộ dữ liệu đầu vào tái lập được theo company code, plant, business partner, material, chứng từ, số lượng, đơn vị, tiền tệ và kỳ.
4. Kiểm chứng trạng thái của PO, invoice, sales order, production order, inspection lot và FI document thay vì chỉ tin thông báo màn hình.
5. Đối soát ảnh hưởng lên MM, SD, PP, QM, FI/CO và khép vòng kiểm thử bằng bằng chứng, defect, retest và regression.

> **Giới hạn áp dụng:** Quy tắc chặn, mã dung sai, transaction code, luồng release và tác động kế toán phụ thuộc SAP ERP/ECC, SAP S/4HANA, phiên bản và cấu hình doanh nghiệp. Các ngưỡng, mã đối tượng và quyết định pass/block trong tình huống dưới đây là **quy tắc kiểm thử giả định đã được chủ nghiệp vụ phê duyệt**, không phải ngưỡng mặc định của SAP hay khẳng định về một hệ thống cụ thể.

## 2. Từ quy tắc nghiệp vụ đến oracle của kiểm thử

### 2.1. Khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Ví dụ cần phân biệt |
|---|---|---|
| **Ngoại lệ (exception)** | Trường hợp không theo luồng xử lý bình thường hoặc cần người/cơ chế khác quyết định | Giá invoice khác PO, GR thiếu hàng, khách vượt hạn mức tín dụng |
| **Dung sai (tolerance)** | Phạm vi chênh lệch được cho phép hoặc dẫn đến cảnh báo/chặn theo cấu hình | Chênh giá invoice so với giá tham chiếu không quá 2% |
| **Phê duyệt (approval)** | Quyết định có thẩm quyền để chuyển trạng thái hay chấp nhận ngoại lệ | Manager duyệt PO vượt hạn mức hoặc người có quyền release block |
| **Warning** | Hệ thống thông báo rủi ro nhưng có thể cho phép tiếp tục theo thiết kế | Chênh nhỏ nằm trong phạm vi cần xác nhận |
| **Hard block** | Không cho thực hiện bước nghiệp vụ bị bảo vệ khi điều kiện khóa còn hiệu lực | Kỳ FI đóng thì không được post theo posting date đó |
| **Payment block** | Chứng từ phải trả có thể đã được post nhưng bị ngăn ở bước thanh toán theo quy trình | Invoice tồn tại trong FI/AP nhưng payment run không được chọn |
| **Release/unblock** | Hành động được cấp quyền để gỡ trạng thái khóa khi đáp ứng điều kiện | Giải tỏa hóa đơn bị block sau khi bổ sung GR/kiểm tra |
| **Exception override** | Chấp thuận xử lý khác quy tắc mặc định, nếu hệ thống/quy trình hỗ trợ | Người có thẩm quyền chấp nhận sai lệch kèm lý do và audit trail |

**Đặc biệt quan trọng:** “không được tiếp tục” có thể có nghĩa **không post được chứng từ**, **post được nhưng bị khóa thanh toán**, **không release được đơn hàng**, hoặc **post được nhưng gắn status cần kiểm soát tiếp**. Không ghi expected result chung chung “SAP báo lỗi” mà phải nêu **bước nào bị chặn, đối tượng nào được/không được tạo và trạng thái nào thay đổi**.

### 2.2. Kiểm thử phải dựa trên điều kiện được xác nhận

Với một quy tắc, hãy ghi dưới dạng:

~~~text
Given  : dữ liệu chủ + chứng từ nguồn + số lượng + giá trị + vai trò + kỳ
When   : người dùng hoặc giao diện thực hiện đúng một hành động
Then   : hệ thống áp dụng rule nào; message/status/document nào xuất hiện
And    : có/không có ảnh hưởng xuống stock, FI/CO, workflow hoặc tích hợp
Evidence: nguồn chứng minh từng kết quả; người chịu trách nhiệm xác nhận
~~~

**Oracle** là tiêu chí khách quan xác định kết quả đúng. Nó không phải dự đoán từ người kiểm thử. Oracle được hình thành từ yêu cầu nghiệp vụ đã phê duyệt, cấu hình được phép áp dụng, quy tắc kế toán và đặc tả tích hợp. Nếu thiếu các yếu tố đó, test phải ghi **“expected result cần được xác nhận”**, không tự suy ra ngưỡng hay quyền mặc định.

### 2.3. Sơ đồ xử lý mẫu

~~~mermaid
flowchart TD
    A["Sự kiện: submit / post / release"] --> B["Kiểm tra dữ liệu và điều kiện tiên quyết"]
    B --> C{"Có hard block?"}
    C -->|Có| D["Từ chối bước bị bảo vệ + log lý do"]
    C -->|Không| E{"Có chênh lệch vượt dung sai?"}
    E -->|Có| F["Block / warning / workflow theo quy tắc"]
    E -->|Không| G{"Cần phê duyệt?"}
    F --> G
    G -->|Cần và chưa đủ| H["Pending approval hoặc trạng thái block"]
    G -->|Không hoặc đã duyệt| I["Ghi nhận nghiệp vụ được phép"]
    D --> J["Kiểm tra không có side effect trái phép"]
    H --> J
    I --> K["Đọc chứng từ đích, FI/CO, stock và audit"]
    K --> L["Đối soát + bằng chứng + kết luận"]
    J --> L
~~~

Trong triển khai thật, thứ tự các bước kiểm tra và việc tạo chứng từ có thể khác sơ đồ. Ví dụ, kiểm tra dung sai hóa đơn trong Logistics Invoice Verification có thể khiến invoice **được post nhưng bị khóa để thanh toán**; mô hình ở đây yêu cầu người kiểm thử **xác định chính xác vị trí kiểm soát**, không giả định một kết quả duy nhất cho mọi trường hợp.

## 3. Xây bộ dữ liệu và ma trận quyết định

### 3.1. Khóa phạm vi ngay từ đầu

| Nhóm dữ liệu | Trường cần nêu trong testcase | Tại sao cần |
|---|---|---|
| Tổ chức | Company code, plant, purchasing/sales organization, controlling area khi có | Quy tắc/phân quyền có thể khác nhau theo tổ chức |
| Master data | Material, supplier/customer, account assignment, credit profile, tax code | Sai dữ liệu chủ có thể kích hoạt block không liên quan rule cần test |
| Chứng từ | PO/item, GR material document/year/item, invoice, sales order, production order | Khóa đối soát và tránh kiểm thử đè dữ liệu cũ |
| Đơn vị | Base UoM và PO/invoice UoM, conversion | Chênh 2 CS không bằng chênh 2 EA |
| Giá trị | Net/gross, tax, currency, rate date, price unit | Không lấy gross so với net hoặc cộng ngoại tệ sai |
| Thời gian | Posting date, document date, delivery date, fiscal period, rule validity | Rule và kỳ có thể thay đổi ở ngày biên |
| Quyền | User role, approver, người khởi tạo, delegation, emergency access | Kiểm thử không đạt nếu một tài khoản có toàn quyền |
| Trạng thái nguồn | Release, GR quantity, outstanding amount, quality/credit status | Phân biệt block do ngưỡng với block do tiền đề khác |
| Môi trường | Client, test cycle, transport/config version, snapshot | Đảm bảo test có thể lặp lại |

Không nên dùng chung một PO hoặc một sales order cho nhiều test ghi sổ nếu trạng thái đã bị thay đổi mà không reset được. **Mỗi test có dataset/case ID và precondition riêng**, hoặc phải chỉ ra thao tác hoàn nguyên có kiểm soát.

### 3.2. Phân lớp trường hợp kiểm thử

| Nhóm test | Vị trí trên miền dữ liệu | Điều muốn chứng minh |
|---|---|---|
| **Positive** | Input hợp lệ, đủ điều kiện | Quy trình bình thường chạy, chứng từ đầy đủ |
| **Negative** | Input thiếu/sai hoặc bị cấm | Bước không được phép bị chặn, không sinh side effect sai |
| **Boundary** | Ngay dưới, **đúng bằng**, ngay trên ngưỡng | Hệ thống diễn giải dấu so sánh đúng |
| **Combination** | Hai hoặc nhiều rule cùng áp dụng | Thứ tự/ưu tiên xử lý, OR/AND và message |
| **Authorization/SoD** | Actor không có quyền hoặc vừa khởi tạo vừa duyệt | Quyền thực thi và tách nhiệm vụ đúng |
| **Lifecycle** | Submit → pending → approve/reject → release → post | Không bỏ qua trạng thái hoặc tự giải block |
| **Integration/retry** | Message trễ, lặp, đảo giao dịch, một bên thành công | Không double-post, có reconciliation và xử lý lại đúng |
| **Regression** | Sau thay đổi customizing, role, workflow, enhancement | Quy tắc khác không bị phá khi sửa một rule |

Một test **trên ngưỡng** mà chỉ xem message chưa đủ. Nếu yêu cầu “invoice bị khóa thanh toán”, phải chứng minh cả **payment block/status** và **payment run không thanh toán** khi chưa được phép.

## 4. Thiết kế kiểm thử dung sai: số tiền, số lượng và dấu bằng

### 4.1. Một quy tắc phải đủ bốn thành phần

Dung sai cần ghi rõ:

1. **Baseline:** chênh với PO price, GR quantity, ordered quantity, invoice amount hay số dự kiến trên hệ thống?
2. **Cách đo:** tuyệt đối, tương đối (%), số lượng, số tiền, theo từng item hay toàn chứng từ, có tính tax/chi phí phụ không?
3. **Điều kiện biên:** dùng **nhỏ hơn** (<) hay **nhỏ hơn hoặc bằng** (≤); nếu kết hợp ngưỡng tiền và % là AND, OR hay thứ tự ưu tiên?
4. **Hành động:** cảnh báo, chặn post, khóa thanh toán, yêu cầu bổ sung chứng từ hoặc gửi người phê duyệt; quyền gỡ khóa thế nào?

Nếu không ghi **baseline**, cùng chênh 2 EA có thể là 2% của 100 EA đặt mua nhưng là 2,5% của 80 EA thực nhận. Đó là hai kết quả khác nhau.

### 4.2. Tình huống đào tạo P2P dùng xuyên suốt

Tất cả giá trị sau là **giả định của bài**, không phải SAP mặc định:

| Dữ kiện | Giá trị |
|---|---|
| Company code / plant | **C001 / VN01** |
| PO / item | **4500002001 / 10** |
| Material và nhà cung cấp | **RM-200 / SUP-02** |
| PO | **100 EA**, giá **500.000 VND/EA**; net PO = **50.000.000 VND** |
| GR đã post | **80 EA**, chứng từ minh họa **5000004001 / 2027 / 001** |
| Giá trị tham chiếu cho 80 EA đã nhận | **40.000.000 VND** |
| Quy tắc giá giả định | Invoice item có chênh giá tuyệt đối **≤ 2%** so với PO unit price thì không bị block **do giá**; **> 2%** thì khóa thanh toán |
| Quy tắc số lượng giả định | Chênh invoice quantity so với **số lượng GR chưa được invoice**, ở đây 80 EA, **≤ 2%** thì không bị block **do số lượng**; **> 2%** thì khóa thanh toán |
| Hành vi khi vượt ngưỡng | Trong môi trường minh họa, **invoice được post nhưng gắn payment block**; cần người có quyền giải tỏa trước khi thanh toán |
| Cấu hình nghiệp vụ | Giả định **GR-based invoice verification** đang được áp dụng, chưa có invoice khác, không có return/reversal, không xét thuế/tỷ giá/rounding trong phép tính |

**Không suy từ ví dụ rằng SAP chuẩn luôn cho invoice vượt GR hoặc luôn post được khi vượt dung sai.** Đặc tả phải xác nhận điều kiện chặn và cách chạy invoice verification tại hệ thống đang kiểm. Chứng từ có thể bị ngăn từ bước kiểm tra khác trước khi tới rule dung sai.

### 4.3. Giá hóa đơn: dưới, đúng và trên ngưỡng 2%

Với invoice quantity giữ **80 EA**:

\[
\text{Price deviation (\%)} =
\frac{|\text{Invoice unit price}-\text{PO unit price}|}
{\text{PO unit price}}\times100\%
\]

| Case | Giá invoice (VND/EA) | Thành tiền 80 EA | Chênh so 500.000 | Kết quả giả định |
|---|---:|---:|---:|---|
| **P01 – Dưới** | 509.500 | 40.760.000 | 9.500/500.000 = **1,9%** | Không block **do giá** |
| **P02 – Đúng biên** | 510.000 | 40.800.000 | 10.000/500.000 = **2,0%** | Không block **do giá** vì dùng ≤ |
| **P03 – Trên biên** | 510.500 | 40.840.000 | 10.500/500.000 = **2,1%** | **Payment block do giá** theo quy tắc giả định |
| **P04 – Sai lệch âm** | 489.500 | 39.160.000 | 10.500/500.000 = **2,1%** | Block nếu quy tắc giả định xét **giá trị tuyệt đối** của chênh; cần kiểm tra cấu hình giá thấp/cao riêng nếu có |

**Kiểm tra số học:** P02 cao hơn giá trị tham chiếu của 80 EA **800.000 VND**; P03 cao hơn **840.000 VND**. Điều này không có nghĩa 840.000 VND luôn được hạch toán một tài khoản chênh lệch cụ thể: **tài khoản và valuation** phụ thuộc price control, material/PO/account assignment và cấu hình MM–FI.

### 4.4. Số lượng hóa đơn: không lẫn với giá

Giữ **unit price = 500.000 VND/EA** để cô lập quantity variance:

\[
\text{Quantity deviation (\%)} =
\frac{|\text{Invoice quantity}-80\ \text{EA}|}{80\ \text{EA}}
\times100\%
\]

| Case | Invoice qty | Chênh GR chưa invoice | % chênh | Kết quả giả định |
|---|---:|---:|---:|---|
| **Q01 – Khớp** | 80 EA | 0 EA | 0% | Không block do lượng |
| **Q02 – Dưới biên** | 81 EA | 1 EA | **1,25%** | Không block do lượng, nếu bước khác không chặn |
| **Q03 – Trên biên** | 82 EA | 2 EA | **2,50%** | **Payment block do lượng** theo quy tắc giả định |
| **Q04 – Không có GR** | 80 EA | Không có baseline hợp lệ | Không tính kiểu chia cho 0 | Kết quả theo rule GR-based IV/điều kiện tiên quyết riêng |

**Lưu ý:** tại dữ liệu này, số lượng EA nguyên làm cho không thể tạo một invoice quantity bằng đúng **81,6 EA** nếu quy trình chỉ chấp nhận đơn vị nguyên. Để test ngưỡng lượng đúng 2% cần một dataset khác có bước lượng cho phép (ví dụ 100 EA baseline và chênh 2 EA), hoặc đơn vị đo có số thập phân theo quy định. Không được “làm tròn” 81,6 thành 82 rồi kết luận đó là test bằng ngưỡng.

### 4.5. Khi cả giá và lượng cùng sai

Nếu invoice **82 EA × 510.500 VND = 41.861.000 VND**, số tiền chênh so GR 80 EA tại giá PO là **1.861.000 VND**. Nhưng một phép so tổng tiền không cho biết phần nào do **quantity variance**, phần nào do **price variance**. Cần chạy:

~~~text
Baseline: 80 EA x 500.000 = 40.000.000 VND
Quantity-only: 82 EA x 500.000 = 41.000.000 VND  => +1.000.000 VND
Price-only for 82 EA:
              82 EA x 10.500  =    861.000 VND  => +861.000 VND
Combined amount:                  41.861.000 VND
Combined deviation:                1.861.000 VND
~~~

Đây là **cách phân rã số học** theo một thứ tự baseline xác định, không phải công thức tiêu chuẩn được SAP dùng trong mọi loại tolerance key. Các bộ kiểm tra giá/lượng có thể dùng **baseline khác nhau, ngưỡng tuyệt đối, % riêng, thứ tự áp dụng hoặc chính sách OR/AND**. Ma trận test phải ghi rõ quy tắc đã cấu hình và **expected block reason(s)** thay vì chỉ mong một thông báo chung.

## 5. Kiểm thử phê duyệt: không chỉ bấm nút Approve

### 5.1. Một approval có nhiều trạng thái

| Giai đoạn | Trạng thái kỳ vọng minh họa | Điều cần kiểm chứng |
|---|---|---|
| Khởi tạo | Draft/Created | Có creator, org, document amount và mã phiên bản |
| Gửi duyệt | Submitted/Pending | Xác định đúng người/nhóm có quyền nhận workflow |
| Đang chờ | Pending | Không cho release/post bước bị bảo vệ nếu policy yêu cầu |
| Chấp thuận | Approved | Lưu approver, timestamp, rule áp dụng, quyết định |
| Từ chối | Rejected/Returned | Trở về sửa hoặc đóng; không biến thành approved |
| Sửa sau duyệt | Changed/Approval reset theo rule | Thay đổi trường nhạy cảm có thể yêu cầu duyệt lại |
| Ủy quyền | Delegated | Quyền ủy quyền có hiệu lực, có dấu vết; không mặc định bypass |
| Thu hồi/hủy | Withdrawn/Cancelled | Chứng từ sau hủy không được tiếp tục tới bước bảo vệ |

**Workflow approval** có thể được kích hoạt qua SAP Business Workflow, Flexible Workflow hoặc cơ chế release riêng của loại chứng từ. Không áp đặt một bộ mã trạng thái chung lên tất cả. Kiểm thử phải xác minh thiết kế **cụ thể** của PO, invoice, credit block, QM UD hoặc journal approval.

### 5.2. Ví dụ luật phê duyệt PO

Quy tắc giả định của doanh nghiệp:

- PO **net value ≤ 50.000.000 VND** có thể phát hành theo quyền purchasing officer bình thường, nếu các tiền đề khác đều đạt.
- PO **net value > 50.000.000 VND** phải được quản lý mua hàng khác người tạo duyệt trước khi release.
- Chỉ **net amount VND đã quy đổi đúng ngày/loại tỷ giá được quy định** mới dùng so ngưỡng trong kịch bản. Không lấy tổng gross có thuế để thay thế.

| Test | Giá trị PO net | Actor và hành động | Expected result |
|---|---:|---|---|
| **A01 – Dưới biên** | 49.999.999 VND | Buyer có quyền release | Không bắt workflow vượt ngưỡng 50 triệu |
| **A02 – Đúng biên** | 50.000.000 VND | Buyer có quyền release | Không bắt workflow vượt ngưỡng vì rule dùng > |
| **A03 – Trên biên** | 50.000.001 VND | Buyer gửi release | Chuyển Pending; chưa được release trước khi duyệt |
| **A04 – Đúng người duyệt** | 50.000.001 VND | Approver độc lập approve | Release được theo workflow; có actor/time/audit |
| **A05 – Tự duyệt** | 50.000.001 VND | Người tạo tìm cách tự approve | Bị từ chối **nếu chính sách SoD này đã được cấu hình/áp dụng** |
| **A06 – Sửa giá sau duyệt** | PO được duyệt rồi tăng lên 60.000.000 | Buyer thay giá | Re-approval hoặc chặn theo rule thay đổi đã xác nhận |

Tình huống A04 không đạt chỉ vì người duyệt bấm được nút Approve: phải kiểm tra **PO release status**, lịch sử workflow và hành vi của bước tạo GR/đơn mua sau đó. A06 cần kiểm tra threshold biến động và field nào làm **reset approval**, không giả định mọi thay đổi đều reset.

### 5.3. Segregation of Duties (SoD) và quyền thực thi

Các câu hỏi cốt lõi khi test bảo vệ nghiệp vụ:

- Người **tạo yêu cầu** có đồng thời được **duyệt yêu cầu** hay không; ai được phép thực hiện theo ma trận quyền đã phê duyệt?
- Người **post** chứng từ có được **hủy/đảo** chứng từ tùy ý không?
- Người có quyền **release invoice payment block** có nhìn được đầy đủ lý do, chứng từ tham chiếu và phê duyệt không?
- Ủy quyền hay emergency access có được cấp theo thời hạn, vai trò, lý do và audit trail không?
- Người dùng có thể **bỏ qua cùng kiểm soát** bằng Fiori, SAP GUI, API, batch import hoặc interface thay vì đi qua workflow không?

Không kết luận “SoD PASS” chỉ vì một tài khoản test thiếu menu. **Quyền backend và khả năng post thực tế** mới là bằng chứng. Cần test role hợp lệ và role không hợp lệ, có user/role ID của môi trường kiểm thử.

## 6. Kiểm thử điều kiện khóa (*blocking conditions*)

### 6.1. Hard block, soft warning và khóa ở bước sau

| Loại kiểm soát | Ví dụ tình huống | Bằng chứng PASS cần kiểm tra |
|---|---|---|
| **Hard block trước khi post** | FI posting date nằm trong kỳ kế toán đã đóng, không có ngoại lệ được phép | Không có chứng từ FI đã post vào kỳ cấm; có thông điệp và log rõ |
| **Hard block tại release** | PO hoặc production order chưa được phê duyệt theo rule bắt buộc | Status không chuyển sang released; bước kế tiếp bị kiểm soát đúng |
| **Warning** | Chênh lệch nhỏ nhưng yêu cầu xác nhận | Message xuất hiện; người có quyền có thể tiếp tục và ghi dấu theo thiết kế |
| **Payment block sau posting** | Supplier invoice vượt mức LIV tolerance và được phép post với block | Invoice/FI posting có thể tồn tại, nhưng payment run không clearing trái phép |
| **Credit block** | Hạn mức tín dụng hoặc rủi ro tín dụng vượt tiêu chí | Sales order/delivery tiếp tục hay bị chặn ở đúng bước theo cấu hình |
| **Stock/quality block** | Hàng ở quality inspection/blocked stock không được xuất theo mục tiêu | Không có goods movement trái loại tồn; kiểm tra QM/stock |
| **Availability/capacity control** | Thiếu component hoặc work center không đủ slot | Rule có thể là warning hoặc block; đối chiếu thiết kế, không suy từ MRP thành hard block |

**Hard block phải có ranh giới chính xác.** Một hệ thống có thể cho tạo sales order bị credit block nhưng không cho release delivery; đó khác với cấm tạo sales order từ đầu. Testcase phải nêu **entry point** và **business action** bị khóa.

### 6.2. Ngày khóa sổ FI: không lách posting date

Giả sử company code C001 đã đóng **posting period 01/2027** cho account type liên quan; **02/2027** đang mở cho người dùng được cấp quyền. Kiểm tra:

| Case | Posting date nhập | Expected theo giả định |
|---|---|---|
| **F01** | 31/01/2027 | Không được post vào kỳ đóng; không tạo FI document đã post |
| **F02** | 01/02/2027 | Có thể post nếu tài khoản, quyền, document type và kiểm tra khác đều hợp lệ |
| **F03** | 31/01/2027 qua API/job | Cùng kiểm soát kỳ đóng áp dụng ở backend; không lách bằng kênh khác |
| **F04** | Thử đảo chứng từ kỳ đã đóng | Kiểm tra reversal date/period hợp lệ theo chính sách; không mặc định đảo về kỳ gốc |

Ở hệ thống thật, mở/đóng kỳ có thể phụ thuộc account type, variant, ledger, special periods và quyền riêng. Nếu nghiệp vụ cần điều chỉnh kỳ cũ, phải có **quy trình mở kỳ/điều chỉnh được phê duyệt**, không tự đặt ngày khác với thực tế chỉ để qua lỗi.

### 6.3. Hạn mức tín dụng trong SD

Giả sử exposure được xác định đúng theo credit-management design, credit limit **100.000.000 VND**, exposure trước đơn mới **75.000.000 VND**, không còn biến động khác:

| Case | Giá trị tăng exposure | Tổng exposure giả định | Kết quả nếu rule chặn khi > limit |
|---|---:|---:|---|
| **C01 – Dưới** | 24.000.000 | 99.000.000 | Không bị block **do limit** |
| **C02 – Đúng** | 25.000.000 | 100.000.000 | Không bị block **do limit** |
| **C03 – Vượt** | 30.000.000 | 105.000.000 | Credit block ở bước được cấu hình |

**Không tự mặc định credit exposure = open AR + order này.** Cách tính exposure, credit segment, currency, risk category, open deliveries, chưa billing và cập nhật credit check tùy giải pháp. Khi kiểm thử phải lấy **giá trị exposure mà chính credit engine sử dụng**, không lấy tổng thủ công từ một báo cáo khác rồi coi là oracle.

### 6.4. Thiếu vật tư và chất lượng trong PP/QM

- **PP:** production order chưa đủ BOM components hoặc work center quá tải. Kiểm tra availability/capacity rule là warning hay hard block tại **release/dispatch/confirmation**; MRP thành công không tự bảo đảm đủ vật tư hoặc năng lực hữu hạn.
- **QM:** inspection lot thiếu kết quả characteristic bắt buộc hoặc mẫu có defect. Kiểm tra user có được ra UD không, UD code có đúng thẩm quyền không, có cần stock posting mới giải phóng stock được không.
- **MM/SD stock:** blocked stock và quality inspection stock không mặc nhiên là unrestricted-use stock. Kiểm tra vật tư theo **material–plant–storage location–batch–stock type** và movement thực tế.

Nếu quy tắc cho phép **override có thẩm quyền**, testcase phải kiểm tra cả nhánh từ chối và nhánh override hợp lệ, gồm lý do, log và ảnh hưởng tồn kho/giá trị sau xử lý.

## 7. Kiểm thử ngoại lệ liên phân hệ: thành công giả và side effect

### 7.1. Một màn hình thành công chưa đủ

| Tình huống | Cần kiểm tra ở nguồn | Cần kiểm tra ở đích |
|---|---|---|
| Invoice LIV vượt tolerance | MM invoice doc, block reason/status | FI/AP posting, payment block và payment proposal |
| PO chưa duyệt | PO release/workflow state | GR/PO follow-on document có bị ngăn khi bắt buộc không |
| Sales order credit blocked | Order/credit status và release authority | Delivery/PGI/billing bị kiểm soát ở bước được cấu hình |
| Production order không đủ vật tư | BOM availability result/order status | Material issue 261, stock có bị âm/trái rule không |
| QM lot reject | Results, defects, UD code, actor | MM stock posting, blocked/quality/unrestricted quantity |
| FI kỳ đóng | Posting date, document type, company/ledger | Không có journal/GL document đã post trái kỳ |
| Interface timeout | Source event ID, message/correlation ID | Không tạo trùng chứng từ khi retry; target posting status |

Đặc biệt với invoice: **“Blocked for payment” không đồng nghĩa “No FI document”**. Nếu nghiệp vụ được phép post invoice có block, FI/AP có thể đã ghi nhận nghĩa vụ, nhưng thanh toán không được thực thi. Cần đối soát **hai oracle độc lập**: (1) FI posting có đúng không; (2) payment run có chọn/clearing hóa đơn đó không.

### 7.2. Không có side effect trái phép

Với một negative test, phải nhìn **trước và sau**:

~~~text
Trước:
  - Chứng từ nguồn: ID, status, amount, qty
  - Stock: available / quality / blocked
  - FI/CO: accounting document hoặc balance liên quan
  - Workflow: approver, pending step

Thao tác bị chặn / thử vượt quyền

Sau:
  - Không có FI/material document ngoài thiết kế
  - Không có stock movement/clearing trái phép
  - Status và log thể hiện đúng lý do chặn
  - Nếu có document nháp/parked/blocked theo thiết kế:
    được nhận diện riêng, không coi là posted thành công
~~~

Nếu có message “Error” nhưng hệ thống đích đã tạo chứng từ trong một phiên xử lý trước đó, cần điều tra **partial commit/idempotency** thay vì tạo lại giao dịch. Với giao diện bất đồng bộ, kết quả tích hợp kỹ thuật và kết quả **business posting** phải được theo dõi riêng.

## 8. Quy trình thực thi một test case có thể tái lập

### Bước 1 — Xác nhận rule và kịch bản

Gắn từng test với **requirement ID, rule version, owner, transport/customizing version, expected block type và acceptance criteria**. Ghi rõ nếu rule chỉ áp dụng theo company code, purchasing org, document type, vendor/customer class, sales area, posting date hoặc role.

### Bước 2 — Chuẩn bị preconditions

Xác nhận master data và giao dịch nền (PO release, GR, available stock, period status, credit exposure, inspection plan, payment method…). Khóa dữ liệu số lượng/giá trị trước test; tránh sử dụng kết quả test trước làm baseline mới mà không thông báo.

### Bước 3 — Thực hiện từng hành động và lưu dấu

Ghi user, timestamp, môi trường, screen/app/API, input, transaction/reference ID, message class/number nếu được hiển thị, cùng status thực tế. Đừng ghép nhiều động tác vào một test khiến không biết step nào gây lỗi.

### Bước 4 — Kiểm chứng state và chứng từ

Tra **nguồn và đích** theo khóa đầy đủ: PO/item, material doc/year/item, invoice/FI accounting doc, production order/operation, inspection lot, sales order/delivery, workflow log. Kiểm tra currency/UoM và posting date. Với test hard block, xác minh **không có chứng từ posted** trái kỳ hoặc trái quyền.

### Bước 5 — Đối soát FI/CO và tồn kho

Khi hệ thống cho phép posting, so số lượng tồn theo stock type và giá trị theo valuation. Khi invoice post có block, kiểm tra AP balance và payment eligibility riêng. Khi giải tỏa block, chạy lại bước bị ngăn và kiểm chứng không có duplicate hoặc side effect không mong muốn.

### Bước 6 — Ghi kết quả và xử lý defect

Phân loại **PASS / FAIL / BLOCKED TEST / NOT APPLICABLE**. FAIL nghĩa là actual khác expected đã phê duyệt; BLOCKED TEST nghĩa là thiếu môi trường, dữ liệu hay quyền nên chưa thực thi được; NOT APPLICABLE nghĩa là quy tắc không thuộc phạm vi cấu hình đã xác nhận. Gắn defect severity, owner, ảnh hưởng FI/MM/SD/PP/QM và bằng chứng retest.

### Bước 7 — Regression và đóng kiểm thử

Sau sửa customizing, workflow, authorization hoặc enhancement, chạy lại **case bị lỗi và các case sát biên/chức năng liên quan**. Không chỉ xác nhận một trường hợp vượt ngưỡng đã block mà bỏ qua trường hợp đúng bằng ngưỡng giờ cũng bị block sai.

## 9. Mẫu testcase và bằng chứng

### 9.1. Mẫu dùng trực tiếp cho UAT/SIT

| Trường | Nội dung cần điền |
|---|---|
| Test ID và business rule | Ví dụ MM-LIV-PRICE-02; price variance ≤2% |
| Phạm vi | C001/VN01, PO document type, invoice verification scenario |
| Prerequisite | PO, GR, material, vendor, tax/currency, approval config, no previous invoice |
| Role | Buyer, invoice accountant, approver, payment user |
| Input | PO item, GR quantity, invoice quantity, invoice unit price, posting date |
| Action | Post/park/submit invoice; trigger release/payment check khi phù hợp |
| Expected | Document/state, warning/block reason, approver, FI/stock effect |
| Negative oracle | Những chứng từ/movement/payment **không được** phát sinh |
| Actual | Số liệu đọc lại, ID chứng từ, message code, timestamp |
| Evidence | Screenshots/logs, workflow history, FI/MM/SD/PP/QM references |
| Verdict | PASS/FAIL/BLOCKED TEST/NOT APPLICABLE, tester, owner, defect ID |

### 9.2. BDD/Gherkin minh họa

~~~gherkin
Feature: Kiểm tra chênh lệch giá invoice khi GR-based IV
  Rule: Tại C001, chênh giá tuyệt đối <= 2% không block do giá;
        vượt 2% thì invoice post với payment block.
  # Đây là đặc tả giả định, không phải cấu hình chuẩn SAP.

  Scenario: Chênh giá đúng 2%
    Given PO 4500002001 item 10 có giá 500000 VND/EA
      And GR hợp lệ còn 80 EA chưa được invoice
      And người dùng có quyền post invoice
    When invoice có quantity 80 EA và unit price 510000 VND
    Then price deviation bằng 2%
      And invoice không bị payment block do price tolerance
      And chứng từ và trạng thái được đối soát tại MM và FI

  Scenario: Chênh giá vượt 2%
    Given cùng cấu hình với dataset cô lập khác
    When invoice có quantity 80 EA và unit price 510500 VND
    Then price deviation bằng 2.1%
      And hệ thống xử lý theo block reason đã xác nhận
      And invoice không được thanh toán trước khi release hợp lệ
      And người không có quyền không thể gỡ block
~~~

**Không được dùng lại một chứng từ đã post cho scenario thứ hai nếu hệ thống không reset được:** BDD ở trên mô tả **cùng cấu hình nhưng hai dataset độc lập**.

## 10. Ma trận kiểm thử trọng yếu

| ID | Tình huống và đầu vào | Expected result theo giả định/đặc tả |
|---|---|---|
| **T01** | Invoice 80 EA × 509.500 | Giá lệch 1,9%, không block do giá |
| **T02** | Invoice 80 EA × 510.000 | Đúng 2%, không block do giá vì quy tắc ≤ |
| **T03** | Invoice 80 EA × 510.500 | 2,1%, payment block; chứng từ FI/AP và eligibility kiểm riêng |
| **T04** | Invoice 80 EA × 489.500 | Sai lệch âm 2,1%; kết quả theo rule trị tuyệt đối đã phê duyệt |
| **T05** | Invoice 81 EA × 500.000 | Quantity variance 1,25%; không block do lượng nếu tiền đề hợp lệ |
| **T06** | Invoice 82 EA × 500.000 | Quantity variance 2,5%; block do lượng theo rule giả định |
| **T07** | Invoice 82 EA × 510.500 | Hai rule cùng vượt; kiểm tra reason/priority và không double-post |
| **T08** | Không có GR nhưng thử GR-based IV | Không chia cho 0; xử lý theo precondition/tolerance riêng |
| **T09** | PO 49.999.999 VND | Không kích hoạt workflow >50 triệu |
| **T10** | PO 50.000.000 VND | Không kích hoạt workflow >50 triệu |
| **T11** | PO 50.000.001 VND | Pending approval, chưa release trước khi duyệt |
| **T12** | Người tạo PO cố tự duyệt khi policy SoD cấm | Không approve được; log actor/authorization |
| **T13** | Sửa PO đã duyệt ở field nhạy cảm | Kiểm tra reset approval theo rule change đã xác nhận |
| **T14** | Role không được quyền release invoice block | Không release được; không xóa lý do block |
| **T15** | Invoice blocked được đưa vào payment proposal | Không được chi trả trái policy; đọc payment log |
| **T16** | Posting date 31/01/2027, kỳ 01 đã đóng | Hard block FI posting; không có FI document trái kỳ |
| **T17** | Posting date 01/02/2027, kỳ 02 mở | Có thể post nếu các điều kiện còn lại hợp lệ |
| **T18** | Credit exposure 75 + 25 triệu | Đúng limit 100 triệu; không block do rule > |
| **T19** | Credit exposure 75 + 30 triệu | Vượt 5 triệu; credit block đúng bước được cấu hình |
| **T20** | QM lot thiếu characteristic bắt buộc | UD bị chặn hoặc override đúng theo policy QM đã xác nhận |
| **T21** | Production order thiếu component | Block/warning đúng tại bước kiểm soát đã thiết kế; không coi MRP là oracle |
| **T22** | Hard-block rule được gọi qua API/batch | Không bypass backend; không có posting trái phép |
| **T23** | Gửi lại event sau timeout nhưng đích đã commit | Idempotent; không tạo thêm chứng từ hoặc thanh toán trùng |
| **T24** | Đảo GR/invoice có liên kết lot/GL | Original–reversal reference, stock/GRIR/FI ròng và trạng thái đúng |
| **T25** | User được ủy quyền hợp lệ theo khoảng thời gian | Quyền và dấu vết delegation đúng; hết hạn thì bị từ chối |
| **T26** | Chỉnh sửa rule/tolerance transport xong | Regression dưới/đúng/trên ngưỡng và workflow liên quan vẫn đúng |

Ma trận trên **không phải danh sách tất cả trường hợp đủ cho mọi SAP project**. Test phải được bổ sung theo chính sách của company code, loại invoice, quy tắc thuế, currency, UoM, customer, vendor, material, nhà máy, phương thức tích hợp và những enhancement thực tế.

## 11. Những lỗi kiểm thử thường gặp và cách sửa

| Cách làm sai | Vì sao không đáng tin | Cách làm đúng |
|---|---|---|
| Test trên 2,1% nhưng không có case đúng 2% | Bỏ qua lỗi dùng < thay vì ≤ | Chạy cả dưới/bằng/trên, giữ baseline cố định |
| So invoice qty với ordered 100 EA thay vì GR 80 EA | Baseline không khớp GR-based IV giả định | Ghi chính xác quantity reference và lượng GR chưa invoice |
| Chỉ thấy message “Blocked” rồi đánh PASS | Có thể block ở bước khác hoặc chưa post FI | Kiểm tra block reason, posting status và FI/AP/payment |
| Chỉ kiểm tra screen UI | API/job có thể có hành vi khác do tích hợp/custom code | Thử mọi đường nghiệp vụ thuộc phạm vi, xác minh backend |
| Tài khoản admin thực hiện mọi bước | Không phát hiện lỗi SoD hoặc quyền thiếu | Dùng vai trò buyer, approver, accountant, payment user riêng |
| Dùng dataset đã từng post | Baseline qty/value bị biến dạng, sinh kết quả không tái lập | Dùng dữ liệu riêng, reset hoặc chỉ rõ trạng thái trước |
| Cho invoice post đồng nghĩa được payment | Lẫn posted AP với payment eligibility | Kiểm tra payment block, clearing document và payment run |
| Đếm cả document hủy và document đảo | Tạo sai lệch/đếm trùng | Dùng original–reversal reference và net movements |
| Quy chênh nhỏ cho rounding mà không kiểm tra | Có thể sai UoM/currency/price unit hoặc tax base | Tái tính theo từng line, hệ số quy đổi và decimals |
| Không ghi người duyệt và điều kiện ủy quyền | Không chứng minh quyền phê duyệt hợp lệ | Lưu workflow/audit history, role, thời gian và quyết định |
| Tự mở kỳ FI hay gỡ block để “test PASS” | Vô hiệu hóa điều kiện cần kiểm tra | Tách negative test và positive test sau phê duyệt chính thức |
| Không regression sau sửa customizing | Rule mới có thể chặn sai giao dịch bình thường | Chạy lại dữ liệu chuẩn và các boundary/exception |

## 12. Bài tập thực hành và đáp án

### Đề bài

**Câu 1.** Với PO giá 500.000 VND/EA và GR chưa invoice 80 EA, invoice 80 EA giá 510.000 VND/EA lệch giá bao nhiêu phần trăm? Theo quy tắc ≤2% trong bài, có bị block **do giá** không?

**Câu 2.** Invoice khác có 82 EA ở giá 500.000 VND/EA. Tính quantity variance so với 80 EA GR và cho biết expected theo ngưỡng ≤2%.

**Câu 3.** Invoice vượt giá và hệ thống ghi nhận payment block. Người kiểm thử không tìm thấy FI-AP document. Có thể coi test đã đạt chỉ vì payment block xuất hiện không?

**Câu 4.** Theo chính sách PO >50.000.000 VND cần quản lý duyệt, PO có giá trị 50.000.000 VND và 50.000.001 VND khác nhau thế nào?

**Câu 5.** Company code C001 đã đóng kỳ 01/2027. Kế toán nhập posting date 31/01/2027, hệ thống trả lỗi nhưng một FI document vẫn tồn tại. Cần phân biệt loại trạng thái chứng từ nào?

**Câu 6.** Credit limit giả định 100 triệu và exposure trước đơn là 75 triệu. Đơn mới 30 triệu phải được xử lý ra sao theo rule > limit? Nếu người dùng tiếp tục tạo được sales order thì test chắc chắn FAIL không?

**Câu 7.** Nêu ít nhất bốn bằng chứng cần kiểm tra khi một invoice bị khóa thanh toán được release và sau đó trả tiền.

<details>
<summary>Đáp án tự đối chiếu</summary>

1. (510.000 − 500.000) / 500.000 × 100% = **2%**. **Đúng biên**, không block **do giá** theo quy tắc giả định; vẫn có thể bị điều kiện khác chặn.
2. (82 − 80) / 80 × 100% = **2,5%**, vượt 2%, **payment block do số lượng** theo policy minh họa.
3. **Chưa đủ.** Đặc tả mẫu yêu cầu invoice **được post** rồi blocked for payment; phải đọc MM invoice và FI document, trạng thái block và payment eligibility. Nếu không có FI document, cần xác minh invoice mới parked/held hay bị ngăn post từ rule khác.
4. **50.000.000 VND** không vượt nên không kích hoạt luồng phê duyệt vượt ngưỡng; **50.000.001 VND** vượt nên Pending và cần approver độc lập.
5. Phân biệt draft/held/parked/failed transaction với **posted FI accounting document**. Negative test yêu cầu không có **posted FI document vào kỳ đóng**; không nhất thiết cấm mọi bản nháp tồn tại.
6. Exposure sau đơn là **105.000.000 VND**, vượt 5 triệu; phải **credit block tại bước được cấu hình**. Chưa chắc FAIL nếu policy cho **tạo sales order ở trạng thái blocked** và chỉ ngăn release delivery/PGI.
7. Cần invoice document và payment block ban đầu; approval/release log gồm actor, timestamp, reason; trạng thái block sau release; payment proposal/clearing document; số tiền, vendor và posting date FI; chứng từ nguồn và sự kiện retry/đảo nếu có.

</details>

## 13. Checklist chốt kết quả kiểm thử

- [ ] Đã xác nhận **rule ID, ngưỡng, baseline, dấu so sánh, currency, UoM và phạm vi tổ chức**.
- [ ] Có test **positive, negative, ngay dưới/đúng/trên ngưỡng, nhiều rule chồng nhau**.
- [ ] Xác định chính xác **warning, hard block, payment block, workflow pending hay credit block** ở bước nào.
- [ ] Mọi test có **preconditions, dataset riêng, vai trò, môi trường, thời điểm và expected oracle**.
- [ ] Approval được kiểm tra cả **đúng người, sai người, tự duyệt, ủy quyền, từ chối và reset khi thay đổi** theo thiết kế.
- [ ] Negative test chứng minh không có **posting, stock movement, payment, release hoặc workflow bypass** trái phép.
- [ ] Đối soát **MM/SD/PP/QM/FI/CO** theo document number, year/item, trạng thái, amount, quantity và posting date phù hợp.
- [ ] Thử **GUI/Fiori/interface/batch** trong phạm vi được triển khai để ngăn đường bỏ qua kiểm soát.
- [ ] Kiểm tra **reversal, partial posting, retry, duplicate, clearing và side effect** khi xử lý ngoại lệ.
- [ ] Mỗi FAIL có defect ID, bằng chứng, owner, mức độ ảnh hưởng, retest và regression.
- [ ] PASS chỉ được ghi khi **trạng thái thực tế và chứng từ đích** phù hợp rule đã được phê duyệt, không chỉ khi màn hình hiện thông báo.

**Nguyên tắc kết luận:** một hệ thống SAP xử lý ngoại lệ tốt không chỉ biết **chấp nhận giao dịch đúng**, mà còn phải **từ chối hoặc kiểm soát giao dịch sai ở đúng bước, theo đúng ngưỡng, đúng vai trò và không tạo tác động kế toán/kho trái phép**. Kiểm thử SAP Functional cần nhìn xuyên từ điều kiện cấu hình, hành động người dùng, workflow và chứng từ nguồn đến trạng thái MM, SD, PP, QM, FI/CO sau cùng; chỉ như vậy mới xác nhận được một quy trình đủ an toàn để vận hành và khóa sổ.
