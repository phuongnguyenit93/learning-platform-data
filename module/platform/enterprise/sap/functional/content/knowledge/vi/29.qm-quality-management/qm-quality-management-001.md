# Xác định điểm kiểm tra chất lượng trong mua hàng, sản xuất và giao bán theo phạm vi kích hoạt

## 1. Bối cảnh và kết quả cần đạt

Trong SAP Quality Management (**SAP QM**), doanh nghiệp không nhất thiết phải kiểm tra một vật tư tại mọi lần di chuyển hoặc mọi công đoạn. Người triển khai cần xác định **sự kiện nghiệp vụ nào cần kiểm tra**, **kiểm tra ở mức nào**, **điều kiện nào khiến hệ thống tự tạo inspection lot** và **kết quả kiểm tra có chặn nhập/xuất/sử dụng hàng hay không**. Lựa chọn này kết nối trực tiếp mua hàng (**MM**), sản xuất (**PP**), bán hàng/giao hàng (**SD**), kho (**Inventory Management**) và đôi khi các bước hạch toán (**FI/CO**).

Đây là một bài thuộc chương **Quản lý chất lượng SAP QM** của dịch vụ **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm bài là **xác định điểm kiểm tra theo phạm vi được kích hoạt**, không triển khai toàn bộ chức năng QA như đánh giá nhà cung cấp, quản lý thiết bị đo, hiệu chuẩn hoặc phân tích chi phí chất lượng.

Kết thúc bài học, người học có thể:

1. Phân loại điểm kiểm tra chất lượng theo **nghiệp vụ kích hoạt**: nhập hàng mua, kiểm tra trong sản xuất, nhập thành phẩm, tạo giao hàng bán.
2. Xác định đúng **inspection lot origin**, **inspection type**, **material/plant**, điều kiện phát sinh lot và mức độ liên quan tới tồn kho.
3. Giải thích vì sao đã có chứng từ PO, production order hoặc sales order nhưng **chưa có inspection lot**, hoặc vì sao có lot mà **chưa có quality inspection stock**.
4. Thiết lập ma trận kiểm thử được cho phép theo từng quy trình và đối chiếu kết quả QM với chứng từ MM/PP/SD, tồn kho và bút toán.

**Giả định phiên bản:** Bài dùng khái niệm phổ biến của SAP ERP/ECC và SAP S/4HANA trong phạm vi QM tích hợp MM, PP và SD. Một số giao dịch SAP GUI, ứng dụng Fiori, chỉ báo hoặc cơ chế xử lý phụ thuộc release, customizing, triển khai kho EWM và phạm vi ứng dụng được cấp quyền. Không áp dụng máy móc mã kiểm tra chuẩn cho những hệ thống đã tùy biến.

## 2. Trước hết phân biệt bốn khái niệm

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Điểm kiểm tra theo quy trình** (*business quality gate*) | Mốc nghiệp vụ mà doanh nghiệp muốn kiểm soát chất lượng: lúc nhập PO, trong công đoạn, lúc nhập thành phẩm, trước xuất giao khách. | **Khi nào** phải kiểm tra và kết quả có cho phép bước kế tiếp không? |
| **Inspection lot origin** | Nhóm nguồn phát sinh lô kiểm tra, gắn với quy trình như mua hàng (01), sản xuất (03/04), giao hàng (10/11/12). | Sự kiện nghiệp vụ **thuộc loại kiểm tra nào**? |
| **Inspection type** | Cấu hình cách xử lý kiểm tra được gán vào origin và được duy trì/kích hoạt cho vật tư trong material master. Ví dụ loại kiểm tra chuẩn 01 thuộc origin 01. | **Vật tư trong plant này** đã được kích hoạt kiểm tra cho nguồn phát sinh đó chưa? |
| **Inspection lot** | Đối tượng giao dịch ghi nhận lượng cần kiểm tra, đặc tính, kết quả, sai lỗi và quyết định sử dụng (*usage decision – UD*) khi áp dụng. | Sự kiện cụ thể đã **tạo lô kiểm tra nào** để thực thi và lưu bằng chứng? |

Trong thuật ngữ chuyên môn SAP QM còn có **inspection point** theo nghĩa kỹ thuật: một điểm lấy mẫu/ghi kết quả lặp lại tại **operation** của task list, ví dụ theo ca, theo mẻ, theo thời điểm hoặc theo vị trí sản phẩm. **Inspection point không đồng nghĩa inspection lot**. Bài dùng cụm “điểm kiểm tra chất lượng” theo **mốc kiểm soát nghiệp vụ**; khi nói đến kỹ thuật inspection point sẽ nêu rõ.

### 2.1. Quyết định kích hoạt là tổng hợp nhiều lớp

~~~mermaid
flowchart TD
    A["Sự kiện: PO GR / production order / production GR / outbound delivery"] --> B{"Sự kiện có QM relevance theo customizing?"}
    B -->|Không| N["Không tự tạo inspection lot theo luồng này"]
    B -->|Có| C{"Material + plant có inspection type phù hợp đang Active?"}
    C -->|Không| N
    C -->|Có| D["Hệ thống chọn inspection type và khởi tạo inspection lot theo quy tắc"]
    D --> E{"Kiểm tra có stock-relevant và post to inspection stock?"}
    E -->|Có| F["Hàng có thể được đưa vào quality inspection stock"]
    E -->|Không| G["Inspection lot vẫn có thể tồn tại nhưng không phong tỏa tồn theo cơ chế đó"]
    F --> H["Kết quả / defects / usage decision"]
    G --> H
    H --> I["Hành động tiếp: chuyển tồn, tiếp tục sản xuất hoặc cho phép xuất giao tùy quy trình"]
~~~

**Lưu ý quan trọng:** Một **inspection lot** là đối tượng kiểm tra; **quality inspection stock** là trạng thái tồn kho. Hai thứ **không phải một**. Có thể tạo lot mà không đưa hàng vào tồn kiểm tra (như kiểm tra trong sản xuất 03 hoặc kiểm tra giao hàng 10), và trong những cơ chế quản lý tồn khác cũng có thể có hàng ở quality inspection stock mà không có lot QM tương ứng. Việc có lot cũng không tự động chứng minh mọi kết quả đã được ghi hoặc UD đã được chấp nhận.

### 2.2. Ma trận nguồn phát sinh chuẩn thường gặp

| Mốc nghiệp vụ | Inspection lot origin | Inspection type chuẩn thường gặp | Sự kiện kích hoạt điển hình | Quan hệ tới tồn kho |
|---|---|---|---|---|
| **Mua hàng** – nhận hàng từ nhà cung cấp theo PO | **01** | **01** | Post goods receipt (GR), ví dụ movement 101 phù hợp | Có thể là **stock-relevant**, hàng vào quality inspection stock nếu chỉ báo tương ứng được bật. |
| **Sản xuất** – kiểm tra đang gia công | **03** | **03** | Tạo/phát hành production hoặc process order theo cơ chế cấu hình, thông thường khi **release** | Không phải GR; lot in-process thường **không tự chuyển tồn thành phẩm** vào QI stock. |
| **Sản xuất** – kiểm tra thành phẩm khi nhập kho | **04** | **04** | Post GR từ production/process order | Có thể stock-relevant; chuyển hàng qua tồn kiểm tra và UD/stock posting. |
| **Giao bán** – delivery tham chiếu sales order | **10** | **10** | Tạo outbound delivery theo loại giao hàng được gán origin | Lot giao hàng **không stock-relevant**; kiểm soát xuất giao qua quy trình UD và PGI. |
| **Giao bán** – delivery không tham chiếu sales order | **11** | **11** | Tạo delivery loại tương ứng theo customizing | Không stock-relevant theo cơ chế lot giao hàng. |
| **Giao hàng tổng quát** – không có customer reference | **12** | **12** | Tạo general delivery theo customizing | Không stock-relevant theo cơ chế lot giao hàng. |

**Origin và inspection type là hai trường khác nhau**, dù nhiều giá trị chuẩn tình cờ trùng số. Ví dụ hệ thống có thể có inspection type **1001** tùy chỉnh thuộc **origin 10**. Khi kiểm tra, luôn đọc **origin của lot thực tế**, **inspection type được chọn** và **cơ chế gán loại**, không chỉ nhìn mã số 01/03/10.

Ngoài phạm vi bài vẫn có origin khác như **02** (goods issue inspection), **05** (other goods receipt), **06** (customer return), **08** (stock transfer) và **09** (recurring inspection). Một movement xuất kho không tự động có nghĩa là origin 10; origin 10 gắn với **outbound delivery** có tham chiếu sales order theo cấu hình, trong khi origin 02 là một quy trình khác.

## 3. Lớp cấu hình chung để xác định “ở đâu phải kiểm tra”

Để xác định một quality gate có thật sự được kích hoạt, cần kiểm tra đủ các tầng liên quan thay vì chỉ bật một cờ.

### 3.1. Material master – QM view, đúng vật tư và plant

Trong **MM03** xem và **MM02** sửa material master (nếu có quyền), chọn **Quality Management** view cho **plant** đang xét, vào **Inspection Setup**:

1. Có inspection type thuộc đúng **origin** mong muốn không?
2. Dòng inspection type đó có chỉ báo **Active** không?
3. Các thuộc tính đã phù hợp chưa: **Post to Inspection Stock** (chỉ áp dụng nơi stock-relevant), **Insp. with Task List**, **Insp. with Material Specification**, **Inspect Charcs**, **Automatic Assignment**, phương pháp sample và chỉ báo điều khiển lot?
4. Có nhiều inspection type cùng origin không, và hệ thống chọn loại ưu tiên hoặc theo quy tắc nào?
5. Việc kích hoạt hoặc bỏ kích hoạt có bị ràng buộc bởi tồn kiểm tra hiện tại không?

**Dòng inspection type tồn tại nhưng chưa Active không đủ để sinh inspection lot** trong quy trình tiêu chuẩn. Thay đổi inspection setup về nguyên tắc tác động tới **lot được tạo sau thời điểm thay đổi**; các lot đã phát sinh không tự thay đổi toàn bộ cấu hình theo bản ghi mới. Các ngoại lệ/điều kiện áp dụng theo release phải kiểm chứng riêng.

Việc kích hoạt **inspection type stock-relevant đầu tiên** khi vẫn còn quality inspection stock có điều kiện xử lý riêng để tránh mất nhất quán QM–MM; không nên tùy tiện kích hoạt/bỏ kích hoạt trên hệ thống sản xuất khi còn tồn treo. Các chỉ báo chi tiết phải được kiểm tra theo version đang dùng.

### 3.2. Customizing: loại sự kiện, cách tạo lot và cách phản ứng

Tại **SPRO / Implementation Guide** trong phần Quality Management (đường dẫn cụ thể tùy release):

- **Inspection Lot Creation**: gắn origin, inspection type, điều kiện kích hoạt và các quy tắc tạo lot.
- **Goods Movement Inspection**: kiểm tra movement type có QM relevance và cách tạo lot ở các nghiệp vụ kho, chẳng hạn GR theo PO hoặc theo lệnh sản xuất.
- **Inspection Type / Control Indicators**: cách chọn loại kiểm tra, sử dụng task list, tính mẫu, gộp lot, xử lý tồn.
- **Production Integration**: liên kết order type, kiểm tra ở thời điểm release và thông tin trong routing/master recipe đối với kiểm tra công đoạn.
- **Sales and Distribution Integration**: gán **inspection lot origin cho delivery type** và quy tắc lựa chọn inspection type theo **usage indicator** hoặc ngữ cảnh delivery khi có.

Nếu một trong các tầng không phù hợp, việc Active ở material master vẫn có thể **không tạo lot ở sự kiện mong đợi**.

### 3.3. Inspection specification là điều kiện để kiểm gì, không nhất thiết là điều kiện tạo lot

Những đối tượng thường dùng:

| Đối tượng | Mục đích |
|---|---|
| **Master Inspection Characteristic – MIC** | Định nghĩa đặc tính cần đo/định tính: kích thước, hàm lượng, ngoại quan, giới hạn và cách đánh giá. |
| **Inspection Plan** | Định nghĩa công đoạn kiểm, đặc tính, sample và thông số cho kiểm tra nhập/kiểm tra giao hàng khi được cấu hình sử dụng. |
| **Routing / Master Recipe** | Chứa công đoạn và đặc tính kiểm tra trong sản xuất (origin 03). |
| **Sampling Procedure / Sampling Scheme** | Cách chọn lượng mẫu; có thể phụ thuộc cỡ lot, đặc tính, mức chất lượng và cấu hình. |
| **Material Specification** | Tập đặc tính kiểm tra có thể dùng thay thế/bổ sung task list trong điều kiện được hỗ trợ. |
| **Inspection Point (kỹ thuật)** | Điểm ghi kết quả lặp lại của operation, ví dụ mỗi 30 phút trong sản xuất. |

**Phân biệt lỗi:** “Không tạo lot” và “lot đã tạo nhưng không gán được inspection plan/không có characteristic để ghi kết quả” là **hai lỗi khác nhau**. Lot có thể được tạo thành công rồi ở trạng thái thiếu specification, không được tự kết luận rằng phải chỉnh lại trigger hoặc bật thêm inspection type.

### 3.4. Usage decision, quality stock và chứng từ phát sinh

Quy trình điển hình:

~~~text
Sự kiện nghiệp vụ → Inspection lot → Inspection specification / sample
                  → Results / defects recording → Usage decision (UD)
                  → Hành động tiếp theo tùy loại lot:
                     - nhập mua / nhập sản xuất: chuyển tồn QI sang unrestricted,
                       blocked, scrap/return ... khi có stock posting phù hợp
                     - kiểm trong sản xuất: phản hồi chất lượng cho quá trình;
                       không tự tạo GR thành phẩm
                     - giao bán: chấp nhận để có thể PGI theo quy tắc kiểm soát;
                       không chuyển hàng vào QI stock bằng UD của lot giao hàng
~~~

**UD không phải chứng từ FI** và **không luôn bằng một bút toán chuyển tồn**. Stock posting (thủ công hoặc qua follow-up action) mới tạo material movement liên quan khi cơ chế có thực hiện posting. Chỉ khi bước kho/hạch toán phát sinh, cần đối chiếu material document và accounting document theo thiết lập valuation/ledger.

## 4. Điểm kiểm tra tại **mua hàng** – từ PO tới GR

### 4.1. Mốc kiểm tra thực tế và đối tượng áp dụng

Quy trình cơ bản:

~~~mermaid
flowchart LR
    A["Purchase Order (MM)"] --> B["Goods Receipt theo PO"]
    B --> C{"QM cho GR + inspection type origin 01 Active?"}
    C -->|Có| D["Inspection lot origin 01"]
    C -->|Không| E["Không có lot 01 từ sự kiện này"]
    D --> F["Ghi kết quả / defects"]
    F --> G["Usage decision"]
    G --> H["Stock posting / phản hồi cho mua hàng"]
~~~

Trong cấu hình chuẩn thường gặp, lot **origin 01** phát sinh khi **post goods receipt** (ví dụ movement **101**) cho dòng PO có vật tư/plant liên quan, nếu movement và material inspection setup cho phép. **Tạo PO chưa đồng nghĩa đã có lot 01**. Trường hợp cần kiểm ngay ở nhà cung cấp trước khi nhận hàng thuộc **source inspection** và có cấu hình/kiểm soát bổ sung; không được đánh đồng nó với GR inspection.

Tại GR, **Post to Inspection Stock** ở inspection setup quyết định cách stock được đặt dưới kiểm tra nếu loại lot stock-relevant và các điều kiện phù hợp. Khi không bật, lot có thể vẫn được tạo nhưng hàng đi vào loại tồn khác theo thiết lập. Trường hợp hàng vào QI stock thường cần quyết định và stock posting hợp lệ để giải phóng dùng hàng.

### 4.2. Chỉ báo QM in Procurement có đủ không?

Không. Nhóm dữ liệu **QM in Procurement** của material master, **QM control key**, **QM procurement active** và **quality info record** theo cặp nhà cung cấp–vật tư có thể điều khiển điều kiện mua hàng: nhà cung cấp được phép hay bị chặn, kiểm soát chứng nhận, yêu cầu chất lượng, source inspection hoặc điều kiện nghiệp vụ khác. Chúng cần được đọc **cùng** inspection setup và điều kiện movement.

Ví dụ chẩn đoán:

- **QM in Procurement đang bật** nhưng inspection type 01 **chưa Active**: không thể coi đây là bằng chứng chắc chắn hệ thống phải sinh lot 01 tại GR.
- **Inspection type 01 Active** nhưng GR dùng movement/luồng không QM-relevant hoặc có xử lý khác theo customizing: cần kiểm tra điều kiện tạo lot của sự kiện cụ thể.
- Lot 01 đã tạo nhưng **không có kết quả đặc tính**: tìm inspection plan/MIC, thông số chọn task list, hiệu lực/usage/status của plan, rồi mới kết luận.
- Có lot 01 nhưng kho báo “không lấy được hàng”: kiểm tra **quality inspection stock**, UD, stock posting và hạn chế của loại tồn, thay vì giả định PO chưa nhập.

### 4.3. Ví dụ đối chiếu nhập mua

Vật tư giả định **RM-QM-01**, plant **VN01**, đơn vị **EA**; PO đặt **120 EA** và GR nhận đủ **120 EA**. Vật tư có inspection type **01 Active**, movement GR có QM relevance, tùy chọn stock-relevant và Post to Inspection Stock được bật. Kết quả mong đợi:

| Mốc | Dữ liệu/bằng chứng | Diễn giải |
|---|---|---|
| Tạo PO | PO 120 EA | Chưa đủ để kết luận có lot origin 01. |
| Post GR 120 EA | Material document; lot origin 01 gắn chứng từ GR/PO | Nhập hàng đồng thời đưa lượng đủ điều kiện vào QI stock nếu cấu hình phù hợp. |
| Ghi kiểm tra | Kết quả đặc tính, defects nếu có | Dữ liệu chất lượng gắn lot, không thay thế chứng từ nhập kho. |
| UD và stock posting | **110 EA** unrestricted, **7 EA** blocked, **3 EA** scrap | **110 + 7 + 3 = 120 EA**. Mỗi hướng xử lý phải có nghiệp vụ chuyển tồn phù hợp. |
| Đối chiếu sau xử lý | Lot, material document/stock balance, PO history, FI khi có | Kiểm tra không còn lượng QI chưa phân phối ngoài dự kiến và định lượng hạch toán nhất quán. |

Số liệu trên chỉ là một **tình huống giả định để thực hành**, không phải cài đặt SAP mặc định hay chỉ định số movement hạch toán cho mọi doanh nghiệp. Cách post scrap, return, batch split hoặc chuyển blocked phụ thuộc cấu hình và quy trình thực tế.

## 5. Điểm kiểm tra tại **sản xuất** – tách kiểm tra công đoạn và nhập thành phẩm

Đây là chỗ dễ bật sai phạm vi nhất: **origin 03** và **origin 04** áp dụng cho **hai sự kiện khác nhau**; có thể cùng được kích hoạt cho một thành phẩm nếu quy trình yêu cầu cả hai.

### 5.1. Origin 03: kiểm tra trong quá trình sản xuất

Mục tiêu: kiểm tra chất lượng **khi sản phẩm còn đang được gia công**, ví dụ nhiệt độ, độ ẩm, lực siết, kích thước tại operation hoặc cuối một bước công nghệ. Để triển khai phổ biến cần:

1. **Material/plant** có inspection type thuộc **origin 03** ở trạng thái **Active**.
2. Production/process order được tạo và đi đến **điểm phát sinh lot** theo thiết lập, thông thường khi **release** order.
3. Nếu ghi đặc tính, **routing/master recipe** có operation và inspection characteristics liên quan; khi cần đo lặp lại, cấu hình kỹ thuật **inspection points** và sampling phù hợp.
4. Các điều khiển QM của order type/production integration và inspection type tương thích.

**Ví dụ:** lệnh sản xuất FG-A 80 EA có operation “Ép” và “Đóng gói”; ở operation “Ép”, kỹ thuật viên ghi độ dày tại từng ca. Khi lot 03 được tạo và có specification, kết quả giúp quyết định tiếp tục sản xuất hoặc xử lý sai lỗi. **Lot 03 không có nghĩa 80 EA đã nhập kho**, và không phải chứng từ thay cho hàng nhập từ sản xuất.

Nếu một order đã release trước khi inspection type 03 được Active, không thể chỉ sửa material master rồi khẳng định tự có lot 03 hồi tố. Phải kiểm tra trạng thái order, logic sự kiện và chức năng được phép trong release đang dùng.

### 5.2. Origin 04: kiểm tra khi nhập thành phẩm từ sản xuất

Mục tiêu: đánh giá **lượng thực nhận từ production/process order**, thường ở bước goods receipt của thành phẩm. Tình huống chuẩn:

- Material/plant có inspection type **origin 04 Active**.
- Goods receipt from production order (ví dụ movement **101** phù hợp) là sự kiện QM-relevant.
- Hệ thống sinh lot **origin 04** cho lượng GR theo quy tắc tạo/gộp lot.
- Nếu cấu hình **Post to Inspection Stock**, lượng nhập có thể nằm ở **QI stock** cho đến khi xử lý kết quả, UD và stock posting.

Trong một số cấu hình, **early lot creation** cho GR từ sản xuất tạo lot sớm theo order item trước khi GR thực tế; không lấy ví dụ “lot 04 luôn chỉ xuất hiện sau GR” làm quy tắc tuyệt đối. Khi điều tra phải xác định tùy chọn tạo lot, thời điểm tạo lot và số lượng GR đã phát sinh.

### 5.3. Hai origin trên cùng một dây chuyền

~~~mermaid
flowchart TD
    A["Production order / process order"] --> B["Release"]
    B --> C{"Origin 03 Active và điều kiện tạo lot?"}
    C -->|Có| D["Lot 03: kiểm trong công đoạn"]
    C -->|Không| E["Không có lot 03 theo cơ chế chuẩn"]
    D --> F["Routing / recipe: đo, ghi kết quả, defects"]
    E --> G["Thực hiện sản xuất"]
    F --> G
    G --> H["Goods receipt từ production order"]
    H --> I{"Origin 04 Active và GR QM-relevant?"}
    I -->|Có| J["Lot 04: kiểm thành phẩm nhận kho"]
    I -->|Không| K["Không có lot 04 từ GR đó"]
    J --> L["UD và stock posting nếu stock-relevant"]
~~~

| Nếu bật | Hệ thống kiểm ở đâu? | Không được suy luận |
|---|---|---|
| Chỉ **03** | Trong công đoạn theo order/routing, nếu có đủ điều kiện | Không suy rằng lúc nhập thành phẩm sẽ tự tạo lot 04 hoặc hàng tự nằm QI stock. |
| Chỉ **04** | Khi GR thành phẩm, hoặc thời điểm tạo lot sớm nếu cấu hình | Không suy rằng hệ thống đã ghi kiểm tra theo từng operation. |
| Cả **03 và 04** | Có thể có hai lot độc lập: kiểm trong quá trình và kiểm lúc nhập kho | Không cộng quantity hai lot thành “sản xuất gấp đôi”. Cùng lượng có thể được kiểm ở hai mốc. |
| Không bật **03/04** | Không có lot theo hai origin này trong luồng chuẩn | Không suy rằng doanh nghiệp không có bất kỳ loại kiểm tra/chất lượng khác. |

### 5.4. Ví dụ kiểm chứng sản xuất

Thành phẩm giả định **FG-QM-04**, plant **VN01**, đơn vị **EA**. Production order đặt kế hoạch **80 EA**; nghiệp vụ hoàn thành và post GR **80 EA**. Inspection type 03 và 04 đều Active, có routing/master recipe và inspection plan phù hợp. Kết quả kiểm chứng dự kiến:

1. Tại release order, theo cấu hình chuẩn, có thể xuất hiện **lot 03** gắn với order để ghi kết quả tại operation. **Không ghi tăng tồn 80 EA** chỉ vì xuất hiện lot này.
2. Khi post GR 80 EA, theo điều kiện cấu hình, xuất hiện **lot 04**; nếu stock posting liên quan được bật, **80 EA** có thể nằm ở QI stock.
3. Sau UD và stock posting của lot 04: giả sử **77 EA** unrestricted và **3 EA** blocked, tổng **80 EA**. Phải đối chiếu với các material document, không ghi tăng thêm lần thứ hai bởi lot 03.
4. Nếu inspection 03 đã đạt nhưng lot 04 còn mở, hàng vẫn có thể chưa được giải phóng khỏi QI stock; kết quả công đoạn **không tự động thay thế** quyết định nhập kho.

Đây là **ca sản xuất độc lập** với ca nhập mua ở mục 4; không cộng các lượng giả định giữa hai ca.

## 6. Điểm kiểm tra tại **giao bán** – từ sales order tới outbound delivery

### 6.1. Đừng đặt nhầm điểm kích hoạt ở sales order hoặc PGI

Đối với giao hàng có tham chiếu đơn bán, trường hợp phổ biến là **inspection lot origin 10**. Trong quy trình tiêu chuẩn đã cấu hình, **lot kiểm tra giao hàng được tạo khi outbound delivery được tạo** cho vật tư phù hợp; không nhất thiết tạo khi lập **sales order** và cũng không đợi tới **post goods issue (PGI)** mới tạo.

~~~mermaid
flowchart LR
    A["Sales order"] --> B["Create outbound delivery"]
    B --> C{"Delivery type gán origin 10 + inspection type active?"}
    C -->|Có| D["Lot 10: kiểm tra trước giao"]
    C -->|Không| E["Không có lot 10 từ delivery đó"]
    D --> F["Record results / defects"]
    F --> G["Usage decision"]
    G -->|Accept, đủ điều kiện| H["PGI / giao hàng"]
    G -->|Reject| I["Dừng hoặc điều chỉnh delivery/batch theo quy trình"]
~~~

Để triển khai quality gate giao bán cần kiểm tra:

- **Delivery type** có được gán đúng **inspection lot origin** trong customizing hay không.
- Material/plant của thành phẩm có inspection type tương ứng origin **10** (hoặc origin khác cho loại delivery khác) được **Active** hay không.
- Nếu hệ thống có nhiều inspection type thuộc cùng origin, quy tắc **usage indicator**/phân loại delivery quyết định loại nào được chọn.
- Có **inspection plan/material specification**, đặc tính và quy tắc lấy mẫu phù hợp với kiểm tra thành phẩm trước giao hay không.
- **Customer/material quality info record** và các yêu cầu đặc thù khách hàng có ảnh hưởng việc chọn thông số kiểm tra hoặc xử lý giao hàng không; không mặc nhiên xem bản ghi này là bắt buộc trong mọi tình huống.
- Cách hệ thống kiểm soát **PGI trước/sau UD** theo cấu hình và chuẩn quy trình đang áp dụng.

Trong quy trình chuẩn đào tạo SAP, nếu yêu cầu **UD chấp nhận trước PGI**, kho chỉ PGI khi quality inspection đã đạt; **UD từ chối** sẽ khiến phải xử lý lại delivery, thay batch/lượng hoặc thực hiện nghiệp vụ khắc phục. Tuy nhiên mọi quy tắc chặn ở hệ thống thực tế cần được kiểm chứng, vì có thể có tùy chỉnh, ngoại lệ hoặc quy trình tích hợp khác.

### 6.2. Origin 10, 11, 12 phân biệt theo ngữ cảnh delivery

| Origin | Trường hợp điển hình | Ví dụ nghiệp vụ | Điểm cần kiểm tra |
|---|---|---|---|
| **10** | Delivery **có tham chiếu sales order** | Khách đặt 60 EA, tạo outbound delivery theo đơn bán | Gán origin cho delivery type, material inspection type 10 Active, UD kiểm soát PGI. |
| **11** | Delivery tới khách **không tham chiếu sales order** | Free-of-charge delivery không đi từ sales order | Delivery type được gán origin 11 và loại kiểm tra tương ứng Active. |
| **12** | General delivery **không có customer reference** | Luồng giao tổng quát được doanh nghiệp định nghĩa | Gán origin 12 phù hợp cho loại delivery; kiểm tra cơ chế hỗ trợ trên release. |

Các lot kiểm tra delivery nói trên **không stock-relevant**. **Không dùng “Post to Inspection Stock” của inspection type 10 để chặn xuất bán** như khi nhập mua origin 01. Quality gate ở đây thường được kiểm soát bằng **UD và trạng thái/điều kiện PGI**, không tạo tồn kiểm tra mới từ lot delivery.

### 6.3. Ví dụ đối chiếu giao bán

Vật tư **FG-QM-10**, plant **VN01**, sales order **60 EA**, outbound delivery **60 EA**. Delivery type của tình huống đã được gán origin 10; inspection type 10 đang Active; áp quy tắc chuẩn cần UD chấp nhận trước PGI.

| Thời điểm | Bằng chứng/kết quả | Cách hiểu |
|---|---|---|
| Lập sales order | Sales order 60 EA | Chưa phải mốc mặc định tạo lot delivery. |
| Tạo outbound delivery | Delivery 60 EA, lot origin 10 (nếu thỏa điều kiện) | Mốc inspection trước giao. |
| Ghi kết quả và UD **Accept** | Lot đạt yêu cầu | Có thể PGI khi các kiểm tra/logistics khác cũng đạt. |
| Post goods issue 60 EA | Material document/stock reduction; FI/CO khi có | PGI là giao dịch xuất tồn/hạch toán; lot 10 **không** chuyển 60 EA vào QI stock. |
| Giả sử UD **Reject** (ca thay thế) | Trạng thái không chấp nhận giao | PGI không được thực hiện trong quy trình chuẩn có chặn; xử lý lại batch/delivery theo chính sách. |

**Accept và Reject là hai nhánh thay thế**, không thực hiện cả hai cho cùng một lô như hai giao dịch cộng dồn. Với hàng quản lý **batch** hoặc có batch split, cần kiểm tra quy tắc tạo inspection lot/partial lot theo từng dòng hoặc batch split để không bỏ sót một phần lượng giao.

## 7. Thiết kế **phạm vi kích hoạt** cho một nhà máy

### 7.1. Ma trận kích hoạt theo material, plant và quy trình

Một hệ thống có thể cùng lúc triển khai:

- **Vật tư mua ngoài** phải kiểm tra khi nhập theo PO (01).
- **Thành phẩm tự sản xuất** phải kiểm tra công đoạn (03) và/hoặc nhập thành phẩm (04).
- **Thành phẩm bán ra** phải kiểm tra trước khi giao khách (10); những delivery đặc thù có thể cần 11 hoặc 12.

Nhưng đây là lựa chọn **theo loại vật tư, plant, quy trình và yêu cầu khách hàng**, không phải quy tắc bật tất cả loại kiểm tra cho tất cả vật tư.

Ví dụ thiết kế giả định:

| Material | Plant | Vai trò | 01 – GR PO | 03 – In-process | 04 – GR production | 10 – Delivery with sales order | Mục đích |
|---|---|---|---|---|---|---|---|
| **RM-QM-01** | **VN01** | Nguyên liệu mua ngoài | **Active** | Không | Không | Không | Kiểm tra đầu vào trước cấp cho sản xuất. |
| **FG-QM-04** | **VN01** | Thành phẩm tự sản xuất | Không | **Active** | **Active** | **Active** nếu có bán ra | Kiểm trong công đoạn, lúc nhập kho và trước giao khách. |
| **FG-QM-10** | **VN01** | Thành phẩm đã có tồn để giao | Không | Không theo tình huống này | Không theo tình huống này | **Active** | Chỉ tập trung kiểm trước giao khách. |
| **RM-QM-01** | **VN02** | Cùng mã nguyên liệu ở nhà máy khác | **Không Active** theo giả định | Không | Không | Không | Cho thấy phạm vi từng plant có thể khác VN01. |

**“Không Active” trong bảng là quyết định phạm vi của ví dụ**, không phải khuyến nghị nghiệp vụ chung. Nhà máy VN02 có thể áp quy trình kiểm bằng kiểm tra nguồn khác, hoặc doanh nghiệp chưa áp dụng QM cho luồng này. Cần có chấp thuận thiết kế và đánh giá rủi ro trước khi bỏ một điểm kiểm tra.

### 7.2. Cách đọc ma trận theo từng trục

1. **Trục đối tượng:** mã material, plant, khi cần thì batch, storage location, process order, delivery item và thông tin đặc thù khác.
2. **Trục sự kiện:** không thể kích hoạt lot 01 nếu chưa có sự kiện GR PO phù hợp; không thể mong lot 10 nếu chỉ có sales order chưa tạo delivery.
3. **Trục cấu hình:** origin gán cho nghiệp vụ, inspection type gán origin, dòng Active của material, movement type/production order/delivery type đúng.
4. **Trục thực thi:** trạng thái chứng từ, ngày nghiệp vụ, quantity, loại stock, inspection plan và kết quả kiểm tra.

Một người dùng hỏi “Vì sao hai vật tư cùng plant nhưng chỉ một vật tư có lot?” thì **so Inspection Setup theo material** trước. Nếu hỏi “Cùng vật tư nhưng có lot khi nhập PO mà không có lúc nhập sản xuất?” thì **so origin 01 với 04 và nguồn chứng từ**, không chỉ so số lượng GR. Nếu hỏi “Có lot nhưng chưa xuất hàng được?” thì **kiểm UD và điều kiện PGI**, không tìm nguyên nhân ở cờ Post to Inspection Stock của origin 10.

### 7.3. Quyết định nên lưu trong thiết kế chức năng

Với từng điểm kiểm tra, tài liệu **functional design/configuration rationale** nên ghi:

| Nhóm thông tin | Dữ liệu cần ghi |
|---|---|
| Phạm vi | Material/material group nào, plant nào, loại PO/order/delivery nào, ngoại lệ có phê duyệt. |
| Điểm kích hoạt | Sự kiện chính xác: GR, order release, GR from production, outbound delivery creation. |
| SAP QM | Inspection lot origin, inspection type, lựa chọn Active và điều khiển selection/customizing. |
| Phương pháp kiểm | Plan/routing/MIC/sampling; kiểm theo lot, operation, batch hay inspection point kỹ thuật. |
| Cơ chế giữ hàng | Có post to QI stock không; nếu không, quy tắc nào chặn bước sau. |
| Kết quả và xử lý | Ai ghi kết quả, ai phê duyệt UD, khi Reject thì blocked/scrap/return/rework/đổi batch như thế nào. |
| Tích hợp | Chứng từ nguồn; giao dịch MM/PP/SD và kho; chứng từ kế toán cần đối chiếu. |
| Test evidence | Số PO, production order, delivery, material document, inspection lot; ảnh/đối chiếu trạng thái trước/sau. |

## 8. Quy trình kiểm chứng trên SAP theo từng luồng

Thực hiện trong môi trường **DEV/QA/training** với tài khoản có quyền thích hợp. Lưu ảnh/bằng chứng trạng thái trước khi thay đổi; **không thay inspection setup của material đang có tồn kiểm tra hoặc chứng từ đang xử lý trên hệ thống sản xuất** nếu chưa có quy trình quản trị thay đổi và đánh giá tác động.

### 8.1. Preflight chung

1. Ghi **SAP release**, client, material, **plant**, đơn vị tính, loại nghiệp vụ, thời điểm kiểm thử và vai trò người thực hiện.
2. Trong **MM03 → Quality Management → Inspection Setup**, tìm inspection type đúng **origin**, ghi **Active**, các chỉ báo **Post to Insp. Stock, Insp. with Task List, Inspect Charcs, Automatic Assignment** và tùy chọn kiểm tra liên quan.
3. Xác minh customizing tương ứng: **goods movement type** cho nhập mua/nhập sản xuất; **production/process order type** và routing/master recipe cho origin 03; **delivery type → inspection lot origin** và lựa chọn inspection type cho SD.
4. Xác minh dữ liệu kiểm tra: MIC, inspection plan hoặc routing, sampling và hiệu lực của chúng; với mua hàng kiểm tra thêm QM control key và quality info record nhà cung cấp nếu quy trình dùng.
5. Ghi số chứng từ gốc, stock loại QI/unrestricted/blocked trước test và trạng thái kiểm tra hiện hữu để loại trừ nhầm lẫn với lot cũ.

### 8.2. Luồng mua hàng: PO → GR → lot 01 → UD

| Hành động kiểm thử | Màn hình/giao dịch SAP GUI phổ biến | Kỳ vọng có thể kiểm chứng |
|---|---|---|
| Xem PO, vendor, material, plant và PO history | **ME23N** | Xác định chính xác PO/item và liệu đã có GR. |
| Xem inspection type 01 Active | **MM03** | Material/plant thuộc phạm vi kiểm tra nhập mua. |
| Post GR theo PO trong môi trường test | **MIGO** hoặc ứng dụng Fiori tương đương | Material document; có lot 01 khi QM relevance đúng. |
| Tìm lot theo material/plant, origin, ngày và chứng từ | **QA32/QA33**, xem lot ở **QA03** khi được hỗ trợ | Inspection lot origin 01 liên hệ PO/GR; kiểm số lượng và trạng thái. |
| Ghi kết quả/defects theo hướng dẫn | **QE51N** hoặc app results recording phù hợp | Characteristics và kết quả được lưu, có bằng chứng inspection. |
| Ghi UD, thực hiện stock posting | **QA11** hoặc app usage decision | Accepted/rejected và lượng chuyển tồn phù hợp. |
| Đối chiếu kho, chứng từ và FI | Stock overview, material document, PO history và accounting document liên quan | Số lượng cân đối; loại tồn, giá trị hạch toán và status đúng. |

**Dấu hiệu sai phạm vi:** PO đã tạo nhưng chưa GR mà người kiểm thử kỳ vọng lot 01; hoặc có GR nhưng chỉ inspection type 04 Active – đó là loại kiểm tra của sản xuất, không thay thế origin 01.

### 8.3. Luồng sản xuất: release order → lot 03; GR → lot 04

| Hành động kiểm thử | Màn hình/giao dịch phổ biến | Kỳ vọng có thể kiểm chứng |
|---|---|---|
| Xem order, material, routing và trạng thái release | **CO03/CO02** (production order) hoặc giao dịch process order tương ứng | Order đúng material/plant và operation; biết đã release hay chưa. |
| Kiểm inspection type 03/04 | **MM03** | Phân biệt từng điểm kiểm tra. |
| Release order trong môi trường thử nghiệm | **CO02** hoặc app quản lý order | Nếu điều kiện đạt, xuất hiện lot **03** gắn order; có dữ liệu operation để ghi kết quả. |
| Ghi kết quả kiểm trong công đoạn | **QE51N**, giao diện inspection points phù hợp | Có đặc tính/điểm kiểm theo routing, không có “GR giả”. |
| Post GR từ production order | **MIGO** hoặc app tương ứng | Nếu 04 Active và GR QM-relevant, có lot **04**; stock QI nếu cấu hình bật. |
| UD và stock posting cho lot 04 | **QA11** hoặc app tương ứng | Release/blocked/scrap được phản ánh trong stock và material document. |

**Dấu hiệu sai phạm vi:** chỉ có lot 03 khi order release nhưng người dùng kết luận hệ thống “quên tạo lot 04”; cần xác minh đã **GR** chưa và **04 Active** hay chưa. Ngược lại, có lot 04 sau GR không chứng minh hệ thống đã thực hiện kiểm tra trong công đoạn 03.

### 8.4. Luồng giao bán: sales order → outbound delivery → lot 10 → PGI

| Hành động kiểm thử | Giao dịch phổ biến | Kỳ vọng có thể kiểm chứng |
|---|---|---|
| Xem đơn bán và item liên quan | **VA03** | Xác nhận vật tư, plant, quantity và khách hàng. |
| Xem delivery type, tài liệu nguồn | **VL03N/VL02N** hoặc app outbound delivery | Delivery có tham chiếu SO (origin 10) hay không. |
| Kiểm Active inspection type 10 và mapping delivery type | **MM03**, **SPRO** | Điều kiện tạo lot phù hợp. |
| Tạo outbound delivery trong test | **VL01N** hoặc ứng dụng tương ứng | Lot **origin 10** được tạo nếu vật tư/delivery nằm trong phạm vi. |
| Ghi kết quả và UD | **QE51N/QA11** hoặc app tương ứng | Lot có UD Accept/Reject có thể đối chiếu với delivery. |
| Kiểm thử PGI sau UD | **VL02N** hoặc app tương ứng | Trong quy trình chặn chuẩn, Accept mới PGI; Reject cần xử lý lại. |
| Xem stock và chứng từ xuất | Material document, delivery document flow, FI/CO khi có | Không tăng QI stock bởi lot 10; stock giảm ở PGI thực tế. |

**Dấu hiệu sai phạm vi:** có sales order nhưng không có lot 10 trong lúc **outbound delivery chưa tạo**; đó thường không phải lỗi QM. Nếu delivery đã tạo mà không có lot, kiểm **delivery type → origin** và inspection type Active trước khi chỉnh inspection plan.

### 8.5. Danh sách chứng từ cần truy vết

~~~text
MUA HÀNG
PO/item ── GR/material document ── Inspection lot (01) ── Results/UD
                                              └─ Stock posting/material document

SẢN XUẤT
Production/process order ── Release ── Inspection lot (03)
             └─ GR/material document ── Inspection lot (04) ── Results/UD
                                                  └─ Stock posting/material document

GIAO BÁN
Sales order ── Outbound delivery ── Inspection lot (10) ── Results/UD
                    └─ PGI/material document (sau khi đủ điều kiện)
~~~

Khi kiểm thử, không chỉ chụp dòng “lot created”. Cần lưu **số lot**, origin/type, **material/plant**, quantity, ngày tạo, **source document và item**, trạng thái specification/results/UD và liên kết tới material document để người khác có thể tái hiện.

## 9. Bộ kiểm thử **positive/negative** theo phạm vi kích hoạt

Các test dưới đây là **những ca độc lập**. Mỗi ca sử dụng dữ liệu test riêng hoặc trạng thái được khôi phục rõ ràng; không cộng số lượng giữa các ca.

| Test | Dữ liệu và sự kiện | Điều kiện kiểm soát | Kết quả mong đợi | Bằng chứng cần lưu |
|---|---|---|---|---|
| **T01 – Mua, có lot** | RM-QM-01, VN01, GR PO 120 EA | Origin/type 01 Active, GR movement QM-relevant | Lot origin 01 cho GR tương ứng | PO, material document, lot, stock type. |
| **T02 – Mua, chưa GR** | PO mới, chưa post GR | Giữ nguyên T01 | Không kỳ vọng lot GR 01 chỉ từ bước tạo PO | PO history và trạng thái GR. |
| **T03 – Mua, tắt phạm vi** | Vật tư test khác, GR PO | Type 01 không Active | Không tự tạo lot 01 theo phạm vi mặc định | MM03 inspection setup, chứng từ GR. |
| **T04 – Sản xuất công đoạn** | Release order 80 EA | Origin/type 03 Active, điều kiện order phù hợp | Lot 03, dữ liệu kiểm operation | Order status, routing, lot origin 03. |
| **T05 – Sản xuất GR** | Post GR 80 EA | Origin/type 04 Active, GR QM-relevant | Lot 04; QI stock nếu Post to Insp. Stock bật | GR, lot origin 04, stock overview. |
| **T06 – Chỉ 03** | Release rồi GR order test | 03 Active; 04 không Active | Có lot 03 từ release nhưng không kỳ vọng lot 04 từ GR này | Hai thời điểm, MM03, lot list. |
| **T07 – Giao bán có lot** | Tạo delivery 60 EA từ sales order | Delivery type gán origin 10; type 10 Active | Lot origin 10, chưa có QI stock riêng vì lot giao hàng | Delivery flow, lot, stock before/after. |
| **T08 – Giao bán chưa delivery** | Chỉ có SO 60 EA | Type 10 Active | Không kỳ vọng lot delivery khi chưa tạo delivery | SO, delivery status, lot list. |
| **T09 – Giao bán ngoài phạm vi** | Delivery type không gán origin 10 trong thiết kế | Giữ type 10 Active | Không kỳ vọng lot 10 từ loại delivery đó | Delivery type config, delivery, lot list. |
| **T10 – Lot thiếu specification** | Có trigger và type Active nhưng thiếu plan hợp lệ | Không đủ task list/spec theo rule | Lot có thể được tạo nhưng không tự nhận đủ characteristics để ghi kết quả | Lot status, error log, plan search. |
| **T11 – Có lot, không QI stock** | GR có inspection lot, Post to Insp. Stock không bật theo rule | Cơ chế cho phép lot không chặn stock | Lot tồn tại nhưng stock không vào QI theo cơ chế này | Lot + chứng từ/stock type thực tế. |
| **T12 – Giao bán Reject** | Delivery có lot 10, kết quả không đạt | Standard gate yêu cầu UD Accept trước PGI | PGI bị chặn hoặc phải chỉnh lại delivery/batch theo quy trình | UD, delivery status, thông báo hệ thống. |

**T03, T06, T09, T11** yêu cầu bộ dữ liệu hoặc thay đổi cấu hình **có kiểm soát**; không khuyến khích bật/tắt trên material/plant thực tế chỉ để chạy negative test. Với kiểm thử có stock, phải nêu rõ **opening balance, quantity, batch, movement và tài liệu tham chiếu** để tránh nhầm với lot hay stock cũ.

## 10. Chẩn đoán nhanh khi phát sinh sai lệch

| Vấn đề người dùng báo | Giả thuyết cần xác minh đầu tiên | Cách phân biệt nguyên nhân |
|---|---|---|
| “PO đã tạo nhưng không thấy quality lot” | **Lot 01 thường sinh khi GR**, chưa chắc từ PO | Kiểm PO history: đã post GR QM-relevant chưa? |
| “GR mua đã post nhưng không có lot” | Type **01** chưa Active, sai plant, movement QM không bật hoặc luồng bị điều khiển khác | So MM03 inspection setup, movement type, chứng từ GR và cấu hình QM. |
| “QM in Procurement đang bật vẫn không có lot” | QM control key không thay thế Active inspection type 01 | Kiểm riêng **QM Procurement** và **Inspection Setup**. |
| “Lot đã tạo nhưng màn hình result trống” | Không gán được inspection plan/spec, indicator hoặc characteristics chưa đúng | Xem lot status, task list selection, MIC, usage, validity, sample. |
| “Có lot mà hàng vẫn ở unrestricted” | Lot tạo nhưng **Post to Insp. Stock** không bật hoặc không áp dụng | Xem stock relevance, chỉ báo tương ứng và material document. |
| “Hàng nằm ở QI stock dù không thấy lot” | Posting vào QI stock và lot creation có thể độc lập; thiếu lot hoặc chọn sai phạm vi tìm | Xem chứng từ IM, plant, batch, stock; rà soát cấu hình QM và lot list. |
| “Order đã release nhưng không có lot 03” | Type 03 chưa Active lúc release, order/routing không đạt điều kiện hoặc cơ chế khác | Kiểm order status/time, origin/type, operation và customizing. |
| “Đã có lot 03 nhưng GR thành phẩm không có lot 04” | Chưa Active 04 hoặc chưa GR QM-relevant | Kiểm riêng event GR và inspection setup 04. |
| “Hai lot 03 và 04 cùng material/quantity, nghi nhập đôi” | Có hai quality gates hợp lệ trên cùng sản lượng | Lot 03 không là material document; kiểm số GR và material document thực tế. |
| “Tạo sales order rồi, chưa có lot 10” | Chưa tạo outbound delivery | Kiểm delivery flow; trigger đúng là delivery creation. |
| “Đã có delivery nhưng không có lot 10” | Sai delivery type mapping, type 10 chưa Active hoặc selection rule khác | Kiểm delivery type → origin, material/plant, type selection. |
| “UD giao hàng rồi vẫn không PGI được” | UD không đạt, status SD/chặn logistics khác hoặc rule chưa thỏa | Kiểm code UD, delivery blocks, picking/batch/credit và application log. |
| “Chỉnh type rồi nhưng lot cũ không đổi” | Thay đổi inspection setup thường áp dụng cho **lot mới** | Đối chiếu thời điểm thay đổi với thời điểm tạo lot. |
| “Một delivery có nhiều lot/partial lot” | Batch split, quy tắc tạo lot theo item/batch | Kiểm batch split, indicator Control of Inspection Lot Creation và cấu trúc lot. |

### Cây quyết định ngắn

~~~mermaid
flowchart TD
    A["Thiếu inspection lot tại sự kiện mong đợi?"] --> B{"Đã có đúng chứng từ/sự kiện kích hoạt?"}
    B -->|Chưa| C["Kiểm tạo GR, release order, GR production hoặc delivery"]
    B -->|Rồi| D{"Xác định đúng origin cho nghiệp vụ?"}
    D -->|Chưa| E["Xem event, movement type, order/delivery type và customizing"]
    D -->|Đúng| F{"Material/plant có inspection type đúng origin Active?"}
    F -->|Không| G["Đối chiếu thiết kế phạm vi và Inspection Setup"]
    F -->|Có| H["Kiểm lot selection, thời điểm, trạng thái, log và ngoại lệ tạo lot"]
    H --> I{"Lot tồn tại nhưng chưa xử lý được?"}
    I -->|Có| J["Xem plan/spec, sample, characteristics, UD và stock/PGI gate"]
    I -->|Không| K["Đối chiếu source document và kết quả thực tế"]
~~~

## 11. Đối chiếu liên phân hệ: QM không thay thế nghiệp vụ kho và hạch toán

Mục tiêu của SAP Functional là phân biệt rõ **chất lượng đã đạt hay chưa**, **tồn kho đã di chuyển hay chưa** và **bút toán có phát sinh hay chưa**.

| Luồng | Giao dịch đầu vào | Giao dịch chất lượng | Giao dịch kho/SD có ảnh hưởng hạch toán | Điều cần đối chiếu |
|---|---|---|---|---|
| **MM – nhập mua** | PO → goods receipt | Lot **01**, inspection results, UD | Material document của GR và stock postings tiếp theo; invoice nếu có | PO item, batch, 120 EA GR, lot quantity, 110/7/3 EA theo nhánh minh họa; giá trị stock và FI nếu phát sinh. |
| **PP – sản xuất** | Production/process order, confirmations, GR | Lot **03** tại công đoạn; lot **04** khi GR | GI vật tư, GR thành phẩm, stock posting, settlement/CO theo quy trình | Lot 03 không nhập hàng; lot 04 gắn GR; kiểm số thành phẩm thực tế và chi phí/giá thành. |
| **SD – giao bán** | Sales order → outbound delivery | Lot **10** khi delivery phù hợp; UD | **PGI** tạo xuất kho và các phát sinh giá vốn theo quy trình; billing ở giai đoạn khác | Delivery quantity, lot 10, UD, PGI status, document flow và material/accounting documents. |

Một số lỗi đối chiếu phổ biến:

- **Bút toán đã có nhưng lot vẫn mở:** có thể GR đã hạch toán rồi, còn UD/stock posting chưa hoàn tất; không suy rằng việc chưa UD làm chứng từ GR tự mất.
- **Lot accepted nhưng tồn chưa đủ dùng:** xem có stock posting từ QI về unrestricted hay chưa, batch/plant/storage location có đúng không và lượng đã được dùng/chuyển chưa.
- **Lot giao bán accepted nhưng chưa ghi nhận giá vốn:** có thể **chưa PGI**; UD không phải posting hàng xuất.
- **Giao hàng có PGI nhưng người dùng không thấy lot:** cần xác minh delivery type, material/plant, ngày tạo lot, chức năng QM có được bật đúng phạm vi không; nếu quy trình phải có gate, đây là sai lệch kiểm soát cần điều tra.

Không suy ra số **bút toán FI/CO** từ số **inspection lots**. Thời điểm, giá trị và tài khoản hạch toán phụ thuộc movement type, valuation, account determination, production costing và các bước logistics thực tế.

## 12. Bài thực hành tổng hợp

Giả sử plant **VN01** có ba quy trình **độc lập**:

**Trường hợp A – Mua hàng.** Material **RM-A**, purchase order **100 EA**, GR dự kiến **100 EA**. Material master có inspection type **01 Active**, movement GR có QM relevance và Post to Inspection Stock được bật. Kỹ thuật viên xác định **92 EA đạt**, **6 EA chờ xử lý** và **2 EA scrap**.

**Trường hợp B – Sản xuất.** Material **FG-B**, production order **75 EA**, có routing/master recipe với đặc tính kiểm tra. Inspection types **03 và 04** đều Active. Order đã release; sau khi sản xuất, doanh nghiệp post GR **75 EA**. Kết quả kiểm thành phẩm cho thấy **73 EA đạt** và **2 EA không đạt**.

**Trường hợp C – Giao bán.** Material **FG-C**, sales order **50 EA**, tạo outbound delivery **50 EA** theo delivery type gắn origin **10**. Inspection type 10 Active; quy trình yêu cầu **UD Accept trước PGI**. Đầu tiên kỹ thuật viên ghi kết quả **Reject** do lỗi ngoại quan; sau khi thay đúng batch/chứng từ giao theo quy trình, đợt kiểm tra mới đạt **Accept**.

**Yêu cầu người học:**

1. Điền **origin**, điểm kích hoạt và **chứng từ nguồn** của mỗi tình huống; nêu chính xác lúc nào có thể có inspection lot.
2. Tính lượng dự kiến đi từng nhánh tồn của **A** và **B** sau khi có UD và stock posting phù hợp; phân biệt **lot 03** với lot 04 trong B.
3. Cho biết trong **C** lúc nào có thể PGI, có hay không **quality inspection stock** do lot 10 tạo, và vì sao **sales order** tự nó chưa đủ.
4. Nếu lot 04 của B không xuất hiện sau GR, hãy liệt kê **ba kiểm tra đầu tiên** trước khi đặt vấn đề lỗi phần mềm.
5. Soạn một dòng bằng chứng cho mỗi ca gồm material, plant, chứng từ nguồn, inspection lot origin/type, ngày, quantity, UD và tình trạng stock/PGI.

### Tự đối chiếu

| Trường hợp | Câu trả lời mong đợi |
|---|---|
| **A – Nhập mua** | Origin **01** ở **GR PO**. Nếu có lot và stock-relevant theo thiết lập, 100 EA vào QI stock lúc GR. Sau UD và stock posting: **92 EA** unrestricted, **6 EA** blocked/chờ xử lý tùy nghiệp vụ được chọn, **2 EA** scrap; **92 + 6 + 2 = 100 EA**. |
| **B – Kiểm công đoạn** | Origin **03** xuất hiện tại điểm kiểm của production order, thông thường **release** theo cấu hình. Lot 03 phục vụ đo/ghi kết quả tại operation, không phải GR 75 EA. |
| **B – Nhập thành phẩm** | Origin **04** được kích hoạt bởi **GR production** hoặc tạo sớm nếu có cơ chế early lot. Kết quả cho GR 75 EA: **73 EA** unrestricted và **2 EA** blocked/scrap tùy quyết định; **73 + 2 = 75 EA**. |
| **C – Delivery** | Origin **10** phát sinh khi **tạo outbound delivery tham chiếu SO** theo config. Nhánh Reject không PGI trong quy trình kiểm soát chuẩn; khi có hàng/batch đạt và **UD Accept**, xử lý PGI nếu các điều kiện SD/kho khác cũng đạt. Lot delivery **không tạo QI stock**. |
| **B – Không có lot 04** | Kiểm **đã GR thật chưa**; type **04 có Active đúng material/plant không**; **movement/inspection lot creation customizing có QM relevance không**. Sau đó mới xem lot selection, early lot, message/log, chứng từ khác. |

**Câu hỏi suy luận:** Nếu doanh nghiệp đã kiểm chất lượng thành phẩm khi GR (**04**) thì còn cần kiểm trước giao bán (**10**) không? Câu trả lời phụ thuộc yêu cầu khách hàng, thời gian lưu kho, khả năng hư hỏng sau bảo quản, điều kiện vận chuyển, batch/serial và rủi ro phát sinh sau GR. Hai origin kiểm **hai thời điểm khác nhau**; có thể cần cả hai, chỉ một hoặc thêm kiểm soát khác. Quyết định phải dựa trên phạm vi nghiệp vụ được duyệt và kết quả kiểm thử.

## 13. Ghi nhớ để triển khai và kiểm chứng SAP QM

1. Muốn xác định **điểm kiểm tra**, hỏi: **sự kiện nào, material/plant nào, origin nào, inspection type nào đang Active, có điều kiện tạo lot nào khác?**
2. **Mua hàng:** origin **01**, thường khi **GR PO**; **QM in Procurement** không tự thay thế inspection setup.
3. **Sản xuất:** **03** kiểm trong công đoạn gắn order; **04** kiểm khi GR thành phẩm. Cùng một sản lượng có thể có cả hai lot với ý nghĩa khác nhau.
4. **Giao bán:** **10** khi delivery tham chiếu sales order; **11/12** cho các loại delivery khác theo cấu hình. Lot giao hàng không tự tạo quality inspection stock.
5. **Lot tạo thành công**, **đặc tính kiểm được gán**, **kết quả được ghi**, **UD hoàn tất**, **stock posting** và **PGI** là các bước riêng. Kiểm từng bước theo chứng từ và trạng thái.
6. Luôn giữ **phạm vi kích hoạt có thể kiểm thử và truy vết**, tránh bật inspection type cho toàn bộ vật tư chỉ vì một yêu cầu kiểm ở một plant hoặc một luồng.

## Tài liệu tham khảo

1. SAP Help Portal – [Inspection Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/e6dfbd53e3acb64ce10000000a174cb4.html): danh mục inspection lot origins và ví dụ inspection types chuẩn 01, 03, 04, 10, 11, 12.
2. SAP Help Portal – [Creation of Inspection Lots](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/3714c453f57eb44ce10000000a174cb4.html): điều kiện tạo lot tự động, nguồn sự kiện, vai trò inspection setup và customizing.
3. SAP Help Portal – [Editing the Inspection Setup](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/fa55b853dcfcb44ce10000000a174cb4.html): yêu cầu Active, chỉ báo inspection type và tác động tới lot được tạo sau thay đổi.
4. SAP Help Portal – [Activating or Deactivating Inspection Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/e722bd534f22b44ce10000000a174cb4.html): các điều kiện khi kích hoạt/bỏ kích hoạt loại kiểm tra liên quan tồn kho.
5. SAP Learning – [Describing the Required Master Data](https://learning.sap.com/courses/performing-quality-management-at-goods-receipt-and-during-goods-movement/describing-the-required-master-data_fce20ccd-d128-4be8-a2b0-7a73852581c0): QM view, inspection types, QM in Procurement và master data.
6. SAP Learning – [Performing Quality Inspection at Goods Receipt](https://learning.sap.com/courses/performing-quality-management-at-goods-receipt-and-during-goods-movement/performing-quality-inspection-at-goods-receipt_ae444a15-af7d-4f17-b217-628c1e51758f): kiểm tra nhập hàng mua và điều kiện tạo lot 01.
7. SAP Help Portal – [Inspections During Production](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/1f14c453f57eb44ce10000000a174cb4.html): lot 03, yêu cầu order và routing/master recipe.
8. SAP Learning – [Processing of Inspection Lots for Goods Receipt from Production](https://learning.sap.com/courses/performing-quality-management-in-production/processing-of-inspection-lots-for-the-goods-receipt-for-the-production-order_df917051-61e8-48a4-b0c9-9e5eb5678406): lot 04, inspection stock, results và UD.
9. SAP Learning – [Maintaining Master Data for Outbound Delivery Inspections](https://learning.sap.com/courses/performing-quality-management-in-sales-and-distribution/maintaining-master-data-for-outbound-delivery-inspections_ef9fa649-89bb-4096-8098-c26598bd9468): origins 10, 11, 12 và dữ liệu cần thiết.
10. SAP Learning – [Working with Quality Inspections for Different Delivery Scenarios](https://learning.sap.com/courses/performing-quality-management-in-sales-and-distribution/working-with-quality-inspections-for-different-delivery-scenarios_f208f29a-341f-4c26-88f5-35d1cb7fe231): gán origin theo delivery type và chọn inspection type.
11. SAP Learning – [Processing an Inspection Lot for Outbound Delivery Inspections](https://learning.sap.com/courses/performing-quality-management-in-sales-and-distribution/processing-of-an-inspection-lot-for-outbound-delivery-inspections_b758b5f4-7e41-4d6f-857f-91cc5f3d0f0c): UD trước PGI và ảnh hưởng batch split.
12. SAP Help Portal – [Stock Posting Options](https://help.sap.com/docs/SAP_ERP/250374f0514e4e0f9057066374265eba/9b13c453f57eb44ce10000000a174cb4.html): phân biệt tạo lot với chuyển hàng vào inspection stock.

> **Lưu ý triển khai:** Kiểm tra lại danh mục inspection types, rule chọn loại, kế hoạch kiểm, hướng xử lý reject, giao dịch và chứng từ thực tế trong **release + customizing của từng hệ thống**. Mỗi ca chỉ có giá trị kiểm chứng khi nêu rõ điều kiện kích hoạt, chứng từ nguồn và bằng chứng kết quả.
