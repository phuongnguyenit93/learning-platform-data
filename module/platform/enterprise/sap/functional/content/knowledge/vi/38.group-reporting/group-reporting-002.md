# Phân biệt company code, đơn vị hợp nhất, nhóm hợp nhất và đối tác nội bộ

## 1. Mục tiêu và bối cảnh

Trong **SAP Functional**, đối chiếu báo cáo tập đoàn đòi hỏi phân biệt ít nhất bốn khái niệm: **company code** trong kế toán FI, **consolidation unit** (đơn vị hợp nhất) trong Group Reporting, **consolidation group** (nhóm hợp nhất) xác định phạm vi báo cáo, và **partner unit** (đơn vị đối tác) nhận diện bên đối ứng của một giao dịch nội bộ. Các đối tượng này cùng xuất hiện trên số liệu nhưng trả lời **những câu hỏi khác nhau**.

Ví dụ, công ty A ghi nhận phải thu công ty B trên sổ FI của **company code A100**. Khi đưa vào báo cáo hợp nhất, số tiền đó thuộc **consolidation unit CU_A**; nếu A và B cùng thuộc **consolidation group G_CORP** trong kỳ báo cáo, đây có thể là khoản cần đối chiếu và loại trừ nội bộ. Trên **dòng phải thu của CU_A**, **partner unit CU_B** cho biết đối tượng nợ. Partner CU_B không có nghĩa dòng đó thuộc sổ kế toán của CU_B, cũng không phải tên consolidation group.

Bài thuộc chương **Báo cáo tập đoàn**, nối dữ liệu chủ tổ chức, bút toán FI, số liệu của các công ty thành viên, chuyển đổi tiền tệ, đối chiếu giao dịch nội bộ và bút toán hợp nhất. Mục tiêu sau bài học:

1. Nhận dạng đúng vai trò và mối quan hệ giữa company code, consolidation unit, consolidation group và partner unit.
2. Thiết kế và đọc ánh xạ **company code → consolidation unit → consolidation group** theo kỳ và phạm vi báo cáo.
3. Truy đối tác nội bộ từ dữ liệu nguồn FI/trading partner sang partner consolidation unit, phát hiện thiếu/sai partner và sai phạm vi loại trừ.
4. Phân biệt số liệu nguồn ở cấp công ty với số liệu sau bước hợp nhất, điều chỉnh và loại trừ.
5. Thiết kế kiểm thử từ bút toán FI đến báo cáo hợp nhất nhằm xác định sai lệch do master data, kỳ, tỷ giá, quyền sở hữu hoặc định danh đối tác.

**Phạm vi áp dụng:** Bài sử dụng thuật ngữ phổ biến của **SAP S/4HANA Finance for group reporting**. Tên ứng dụng, giao diện, cấu hình mapping và bước trong **Data Monitor/Consolidation Monitor** có thể khác theo phiên bản và kiến trúc triển khai. Không giả định mọi company code dùng cùng SAP instance hoặc mọi consolidation unit đều có nguồn kế toán trực tiếp trong S/4HANA. Các nhóm công ty, mã đơn vị và tiền tệ bên dưới là dữ liệu minh họa.

## 2. Bốn đối tượng và câu hỏi mỗi đối tượng trả lời

| Khái niệm | Câu hỏi nghiệp vụ | Cấp dữ liệu / trách nhiệm | Ví dụ minh họa |
| --- | --- | --- | --- |
| **Company code (BUKRS)** | Pháp nhân/đơn vị kế toán nào **ghi nhận chứng từ nguồn**? | FI: ledger, fiscal year, tài khoản G/L, khách hàng/nhà cung cấp, giao dịch và báo cáo sổ công ty | A100 |
| **Consolidation unit (CU)** | **Đơn vị báo cáo hợp nhất nào** mang số liệu vào tập đoàn? | Group Reporting: đơn vị được thu thập, chuẩn hóa và báo cáo theo FS item, kỳ, tiền tệ, đối tác | CU_A |
| **Consolidation group (CG)** | **Tập hợp đơn vị nào** được báo cáo chung, theo phương pháp và tỷ lệ sở hữu nào ở một kỳ? | Cấu trúc phạm vi hợp nhất; có thể có nhóm con và điều kiện sở hữu/hiệu lực | G_CORP |
| **Partner consolidation unit (PU)** | Một dòng số liệu của CU này liên quan **đơn vị đối ứng nào**? | Chiều đối tác trên dữ liệu hợp nhất để đối chiếu/loại trừ IC | CU_B |

**Mẹo phân biệt:** Company code trả lời **ghi sổ ở đâu**; consolidation unit trả lời **báo cáo dưới đơn vị nào**; consolidation group trả lời **được hợp nhất với ai**; partner unit trả lời **giao dịch hoặc số dư liên quan bên nào**.

### 2.1. Company code là phạm vi hạch toán FI

Company code xác định đơn vị kế toán lập chứng từ và báo cáo theo hệ thống ERP. Một accounting document FI thường mang company code, fiscal year, document number, G/L, số tiền theo các loại tiền tệ, posting date và các chiều nghiệp vụ khác. Trong triển khai nhiều pháp nhân, **company code A100** của công ty A và **company code B200** của công ty B thường có sổ riêng.

Một company code **không tự tạo ra phạm vi hợp nhất**. Chỉ vì hai company code nằm cùng một hệ thống S/4HANA không có nghĩa chúng thuộc cùng nhóm hợp nhất, cùng phương pháp hợp nhất hoặc phải loại trừ giao dịch giữa chúng. Cũng không nên dùng **company code** thay cho **consolidation unit** khi nguồn là đơn vị ngoài SAP hoặc dữ liệu đã được tổng hợp ở đơn vị báo cáo được phê duyệt.

### 2.2. Consolidation unit là đối tượng cung cấp số liệu tập đoàn

Consolidation unit thường tương ứng **một pháp nhân/đơn vị báo cáo**, nhận dữ liệu tài chính theo hệ thống tài khoản báo cáo hợp nhất (**FS items**) và các chiều khác như subitem, partner unit, kỳ, phiên bản và tiền tệ. Với công ty dùng S/4HANA tích hợp, một company code thường được **ánh xạ** đến consolidation unit. Với công ty chưa kết nối ERP chung, dữ liệu có thể được **upload, thu thập hoặc tích hợp** từ nguồn ngoài rồi gắn vào consolidation unit.

Quan hệ một company code ↔ một consolidation unit là **mô hình triển khai thường gặp**, không phải định luật nghiệp vụ. Việc gộp, tách hoặc tạo đơn vị đặc biệt phải dựa trên thiết kế Group Reporting, phạm vi báo cáo và cơ chế nguồn dữ liệu hỗ trợ; không tự dựng ánh xạ một–nhiều hoặc nhiều–một khi chưa kiểm chứng chức năng và yêu cầu kế toán. Một consolidation unit không được coi là một tài khoản G/L, một cost center hay một plant.

### 2.3. Consolidation group là phạm vi hợp nhất theo kỳ

Consolidation group tập hợp các consolidation units và có thể có **nhóm con (subgroup)** theo cấu trúc sở hữu/báo cáo. Tư cách thành viên, ngày hiệu lực, tỷ lệ sở hữu, tỷ lệ kiểm soát và **consolidation method** là những thông tin cần khảo sát. Một đơn vị có thể được đưa vào phạm vi ở kỳ này nhưng không có mặt ở kỳ trước, do mua/bán công ty, tái cơ cấu hoặc thay đổi kỳ hiệu lực.

Tỷ lệ sở hữu **không tự quyết định** rằng phải nhân mọi dòng doanh thu/tài sản với cùng một tỷ lệ. Ví dụ, một công ty con được kiểm soát nhưng tỷ lệ sở hữu dưới 100% có thể được **hợp nhất toàn bộ** và phản ánh **lợi ích cổ đông không kiểm soát (NCI)** theo chuẩn mực áp dụng. Một khoản đầu tư không kiểm soát có thể theo phương pháp khác, chẳng hạn vốn chủ sở hữu. Phải theo **consolidation method và quy tắc kế toán được phê duyệt**, không lấy phần trăm sở hữu làm công thức chung.

### 2.4. Partner unit là chiều đối ứng, không phải một đơn vị được cộng thêm

Partner unit được ghi trên các **dòng số dư/giao dịch** để xác định quan hệ với một consolidation unit khác. Ví dụ trên dòng khoản phải thu:

| Consolidation unit (chủ số dư) | FS item | Partner unit | Amount |
| --- | --- | --- | ---: |
| CU_A | Phải thu nội bộ | CU_B | +100 |
| CU_B | Phải trả nội bộ | CU_A | −100 |

Trong bảng này, **CU_A và CU_B đều là đơn vị hợp nhất** ở cột thứ nhất; khi xuất hiện ở cột partner chúng đóng vai trò **bên đối ứng**. Không tạo một “consolidation unit mới” từ partner, cũng không cộng hai dòng thành bốn công ty.

Trên FI, thông tin **trading partner** (thường được gọi theo trường **VBUND** trong các luồng phù hợp) có thể là một nguồn để xác định partner consolidation unit, thông qua dữ liệu chủ và mapping được cấu hình. Không mặc định VBUND luôn được điền, luôn bằng company code bên đối ứng, hoặc tự ánh xạ 1:1 sang CU. Tùy nguồn, một partner cũng có thể được đưa vào qua thu thập dữ liệu và mapping khác. Giao dịch **bên ngoài tập đoàn** thường không có partner CU trong phạm vi hợp nhất cần loại trừ; cách thể hiện đối tác bên ngoài phụ thuộc thiết kế và breakdown requirements.

## 3. Quan hệ tổ chức: từ sổ công ty đến phạm vi báo cáo

### 3.1. Ví dụ tổ chức minh họa

Giả sử tập đoàn có ba doanh nghiệp:

| Công ty pháp lý | Nguồn kế toán | Company code | Consolidation unit | Thành viên nhóm G_CORP kỳ 03/2027? |
| --- | --- | --- | --- | --- |
| Công ty A | S/4HANA FI | A100 | CU_A | Có, công ty mẹ |
| Công ty B | S/4HANA FI | B200 | CU_B | Có, công ty con |
| Công ty C | ERP bên ngoài | Không có trong hệ thống S/4HANA nguồn này | CU_C | Có, nhận dữ liệu upload |
| Nhà cung cấp X bên ngoài | Chứng từ AP của A/B | Không phải company code của tập đoàn | Không thuộc CU trong G_CORP | Không |

Giả định **A sở hữu 100% B và C** trong ví dụ chính, các công ty được hợp nhất theo phương pháp phù hợp và có kỳ hiệu lực bao phủ **03/2027**. Các tỷ lệ này dùng để minh họa cấu trúc, không hàm ý mọi group đều có cấu trúc đơn giản như vậy.

~~~mermaid
flowchart TB
    G["Consolidation group G_CORP"] --> A["CU_A — công ty A"]
    G --> B["CU_B — công ty B"]
    G --> C["CU_C — công ty C"]
    A100["FI company code A100"] -->|Ánh xạ nguồn| A
    B200["FI company code B200"] -->|Ánh xạ nguồn| B
    EXT["Hệ thống kế toán ngoài SAP / upload"] -->|Gán dữ liệu hợp nhất| C
    A -.->|"Giao dịch nội bộ: partner CU_B"| B
    B -.->|"Đối ứng: partner CU_A"| A
~~~

Mũi tên đứt giữa CU_A và CU_B biểu thị quan hệ **đối tác trên giao dịch**, không phải quan hệ cha–con sở hữu. Việc CU_B có thuộc G_CORP hay không được kiểm tra bằng **nhóm và kỳ**, không bằng sự hiện diện của một mã partner.

### 3.2. Những quan hệ dễ bị suy đoán sai

| Suy luận sai | Cách hiểu đúng |
| --- | --- |
| Hai company code dùng cùng SAP ⇒ tự động là giao dịch nội bộ cần loại trừ | Kiểm tra cả **phạm vi consolidation group, kỳ và bản chất giao dịch** |
| Một company code = một consolidation group | Company code là đơn vị hạch toán; group gồm nhiều **consolidation units** theo cấu trúc hợp nhất |
| CU là tên khác của company code | CU có thể nhận dữ liệu từ FI tích hợp hoặc nguồn khác; có ánh xạ nguồn cần quản trị |
| Partner unit chính là công ty đang ghi nhận số dư | Partner unit là **đối tác** của đơn vị mang số dư; phải kiểm tra cặp CU/partner |
| Được ghi partner CU_B ⇒ chắc chắn loại trừ được | Cần đúng **FS item, breakdown, matching rules, consolidation scope, phương pháp và số đối ứng** |
| Không có trading partner ⇒ mọi giao dịch đều external | Có thể do dữ liệu thiếu/mapping sai; phải kiểm chứng chứng từ và đối tác thật |
| Tỷ lệ sở hữu 80% ⇒ loại 80% mọi giao dịch IC | Tùy phương pháp hợp nhất, NCI và quy tắc eliminations; không dùng nhân tỷ lệ chung |

## 4. Các chiều dữ liệu liên quan phải đối chiếu cùng nhau

Một dòng nguồn được đưa vào consolidation có thể chứa hoặc được gán:

| Chiều | Ý nghĩa kiểm chứng | Tình huống sai lệch |
| --- | --- | --- |
| **Consolidation unit** | Ai đang báo cáo số tiền? | Company code A100 bị map nhầm CU_B |
| **Consolidation group** | Dòng có nằm trong scope báo cáo kỳ này không? | CU_C bị bỏ ngoài group dù đã mua trong kỳ |
| **Partner unit** | Dòng có đối ứng với đơn vị nào? | AR của CU_A thiếu partner CU_B |
| **FS item** | Số tiền nằm ở hạng mục tài chính hợp nhất nào? | G/L phải thu nội bộ map vào phải thu bên ngoài |
| **Subitem / movement type** | Phân tích biến động, phát sinh, đầu kỳ/cuối kỳ hoặc các breakdown theo thiết kế | Cần đối chiếu balance sheet movement nhưng thiếu subitem |
| **Consolidation version** | Tập quy tắc/phạm vi báo cáo đang chạy | Nguồn actual so với phiên bản điều chỉnh hoặc kế hoạch |
| **Fiscal year, period** | Thời điểm có hiệu lực của số liệu và thành viên group | Một bên ở 03/2027, bên kia ở 04/2027 |
| **Currency** | Local/transaction/group currency và bước dịch tỷ giá | Hai đơn vị khớp ngoại tệ nhưng lệch group currency |
| **Document/source type** | Dữ liệu FI được release, dữ liệu upload, manual group journal, elimination posting | Cộng chồng số nguồn và số đã loại trừ |
| **Consolidation method / ownership** | Cách đưa đơn vị vào báo cáo và xử lý NCI | Phương pháp sai dẫn tới số tổng hợp sai |

**FS item** là danh mục tài khoản/hạng mục dùng cho báo cáo hợp nhất; khác với **G/L account** trong company code. Mapping G/L → FS item cần được rà soát theo chart of accounts, movement, partner requirement và các phân loại đặc thù. Các trường dùng thực tế, giá trị hợp lệ và tên task phụ thuộc cấu hình Group Reporting.

## 5. Từ FI đến Group Reporting: chuỗi thu thập và hợp nhất

### 5.1. Tách sổ nguồn, dữ liệu hợp nhất và bút toán hợp nhất

~~~mermaid
flowchart TD
    F1["FI company code A100"] --> R["Mapping tài khoản/đối tượng, release dữ liệu"]
    F2["FI company code B200"] --> R
    F3["Báo cáo tài chính công ty C"] --> U["Upload/collection CU_C"]
    R --> D["Dữ liệu báo cáo CU_A, CU_B"]
    U --> G["Dữ liệu Group Reporting theo CU, FS item, partner, kỳ"]
    D --> G
    G --> V["Data Monitor: kiểm tra completeness và validation"]
    V --> T["Chuyển đổi tiền tệ và các bước hợp nhất phù hợp"]
    T --> M["Đối chiếu, loại trừ nội bộ và điều chỉnh"]
    M --> O["Báo cáo theo consolidation group G_CORP"]
~~~

Đây là **luồng khái quát**, thứ tự chi tiết của currency translation, eliminations, consolidation of investments, validation và group adjustments phụ thuộc task sequence của từng triển khai. Dữ liệu nguồn từ **FI** không biến mất khi hệ thống lập bút toán hợp nhất; báo cáo cần phân biệt **số trước điều chỉnh**, **số điều chỉnh/loại trừ** và **số sau hợp nhất**.

**Data Monitor** thường phục vụ thu thập, chuẩn hóa/đánh giá tính đầy đủ của dữ liệu đơn vị; **Consolidation Monitor** phục vụ các tác vụ hợp nhất như chuyển đổi tiền tệ, loại trừ và các bước liên quan theo cấu hình. Người dùng cần xác định thực tế task nào đã chạy, có lỗi hay chưa và có đang xem cùng một **version, fiscal year, period, group** không. Không dùng trạng thái một chứng từ FI là “posted” để suy ra đã hoàn thành mọi bước hợp nhất.

### 5.2. Các điểm cần quản trị khi ánh xạ

| Điểm mapping | Đầu vào | Đầu ra mong muốn | Lỗi có thể xảy ra |
| --- | --- | --- | --- |
| **Company code → CU** | A100 trong FI | CU_A trên dữ liệu hợp nhất | A100 map sai CU; thiếu hiệu lực tại kỳ cần báo cáo |
| **G/L → FS item** | G/L nội bộ/ngoài nhóm | FS item phù hợp tính chất tài chính | Khoản phải thu IC bị đưa vào external receivable |
| **Trading partner → partner CU** | Mã đối tác trên dòng nguồn | CU_B nếu là quan hệ nội bộ hợp lệ | Trống, sai mã, đối tác đổi cấu trúc nhưng chưa cập nhật |
| **Source → group data** | FI release hoặc upload | Dữ liệu theo CU và version/kỳ, không trùng | Cùng số đã release lại upload thêm |
| **CU → group membership** | CU_A, CU_B, CU_C và kỳ | Thành viên G_CORP theo effective dates | Thiếu đơn vị mới mua, còn đơn vị đã thoái vốn |
| **Ownership/method** | Cơ cấu sở hữu và phương pháp | Xử lý phù hợp kế toán hợp nhất | Lấy tỷ lệ sở hữu làm tỷ lệ loại trừ mọi dòng |
| **Currency translation** | Local currency, group currency, rate/rule | Giá trị group currency hợp lệ | Áp một tỷ giá cho mọi FS item, lệch do rounding hoặc kỳ |

Ở bước kiểm chứng, cần lưu cả **số nguồn và số sau mapping**, chứ không chỉ tổng báo cáo hợp nhất. Việc sửa **FS item mapping** và **partner mapping** là hai loại sửa khác nhau; một dòng có partner đúng nhưng FS item sai vẫn có thể không được chọn cho chương trình matching/elimination.

### 5.3. Partner unit xuất hiện từ đâu?

Trên bút toán FI của company code A100, thông tin đối tác có thể được xác định từ customer/vendor business partner master, trading partner hoặc trường nhập trong bút toán tùy thiết kế. Khi số liệu được đưa vào Group Reporting, hệ thống cần biết **đối tác đó tương ứng CU nào** nếu giao dịch thuộc nội bộ. Với dữ liệu upload, đơn vị gửi số liệu có thể cung cấp **partner CU** trực tiếp theo mẫu được phê duyệt.

Không mặc định:

- Partner G/L account, **trading partner trong FI**, **partner consolidation unit** và **business partner number** là cùng một mã.
- Mọi giao dịch giữa hai company code của hệ thống đều loại trừ trong **mọi consolidation group**.
- Dòng có partner trống là giao dịch ngoài tập đoàn; có thể do mapping hoặc dữ liệu chủ chưa đầy đủ.
- Cùng một partner CU trên hai dòng nghĩa là hai dòng phải cộng lại thành một số tiền, vì một bên có thể là doanh thu, bên kia là phải thu.

## 6. Ví dụ đối chiếu và loại trừ giao dịch nội bộ

### 6.1. Tình huống minh họa và dữ liệu FI

Giả sử **CU_A và CU_B đều là đơn vị được hợp nhất toàn bộ trong G_CORP**, cùng kỳ **03/2027** và cùng **group currency USD** cho bài toán số đơn giản. Hai company code **A100** và **B200** ghi nhận giao dịch **A cung cấp dịch vụ cho B**, giá **100 USD**, **không xét thuế, chênh tỷ giá, margin trong hàng tồn, khoản dở dang hoặc nghiệp vụ khác**. B đã nhận đủ dịch vụ, ghi nhận chi phí trong cùng kỳ; hai bên chưa thanh toán.

Ở sổ FI nguồn:

| Company code | Bên ghi sổ | Tài khoản | Nợ USD | Có USD | Trading partner theo thiết kế |
| --- | --- | --- | ---: | ---: | --- |
| A100 | Công ty A | Phải thu B | **100** | – | B |
| A100 | Công ty A | Doanh thu dịch vụ | – | **100** | B |
| B200 | Công ty B | Chi phí dịch vụ | **100** | – | A |
| B200 | Công ty B | Phải trả A | – | **100** | A |

Sau release/mapping vào Group Reporting, giả sử các dòng nội bộ được gán đúng:

| CU báo cáo | FS item | Partner CU | Dư Nợ USD | Dư Có USD |
| --- | --- | --- | ---: | ---: |
| CU_A | Phải thu nội bộ | CU_B | **100** | – |
| CU_A | Doanh thu nội bộ | CU_B | – | **100** |
| CU_B | Chi phí nội bộ | CU_A | **100** | – |
| CU_B | Phải trả nội bộ | CU_A | – | **100** |

**Đọc bảng:** Hai dòng của CU_A thuộc đơn vị báo cáo **CU_A**, dù có cùng **partner CU_B**. Tương tự hai dòng của CU_B thuộc **CU_B**. Chúng phải được chọn đúng theo **đối ứng giữa các FS item** và chiều partner; không ghép phải thu CU_A với doanh thu CU_A làm hai bên của cùng một khoản nợ.

### 6.2. Đối chiếu hai cặp trước khi loại trừ

| Cặp kiểm tra | Dòng CU_A | Dòng CU_B | Kết quả cùng kỳ, cùng tiền tệ |
| --- | --- | --- | --- |
| **Số dư công nợ** | AR nội bộ 100, partner CU_B | AP nội bộ 100, partner CU_A | **Khớp 100 USD** |
| **Doanh thu – chi phí** | Revenue nội bộ 100, partner CU_B | Expense nội bộ 100, partner CU_A | **Khớp 100 USD** |

Với giả định hai đơn vị nằm **cùng phạm vi hợp nhất toàn bộ**, bút toán loại trừ minh họa có thể diễn giải theo hai phần, tính bằng USD:

| Loại trừ ở cấp group | Nợ | Có |
| --- | ---: | ---: |
| Giảm doanh thu nội bộ | Revenue 100 | – |
| Giảm chi phí nội bộ | – | Expense 100 |
| Xóa phải trả nội bộ | AP 100 | – |
| Xóa phải thu nội bộ | – | AR 100 |

Hai cặp ghi Nợ/Có cân nhau: **100 = 100** với P&L, **100 = 100** với balance sheet. Từ góc nhìn toàn tập đoàn, doanh thu và chi phí giao dịch giữa A–B không phải doanh thu/chi phí với bên ngoài; phải thu và phải trả A–B cũng không phải công nợ đối ngoại. **Bút toán elimination được lập ở phạm vi Group Reporting**, không có nghĩa xóa hoặc hủy hóa đơn/bút toán pháp lý trên company code A100, B200.

### 6.3. Chênh lệch không được ép khớp

Giả sử ở cùng kỳ:

- CU_A báo **AR nội bộ 120 USD, partner CU_B**.
- CU_B báo **AP nội bộ 100 USD, partner CU_A**.

**Chênh lệch đối chiếu = 120 − 100 = 20 USD.** Phải điều tra xem có 20 USD hóa đơn A đã ghi kỳ này nhưng B chưa nhận, credit memo chưa ghi hai bên, tỷ giá khác, sai partner, sai FS item hoặc chứng từ bù trừ chưa cập nhật. Đối với bài toán có cùng USD nên **không dùng chênh lệch quy đổi** như lý do tự động.

Về số học, **100 USD là phần có đối ứng đã thấy**, **20 USD chưa được đối chiếu**; điều này **không đồng nghĩa hệ thống được tự động loại trừ 100 USD rồi bỏ 20 USD**. Xử lý và điều kiện chạy elimination phải theo policy và cấu hình (matching, tolerance, difference handling), quy trình điều chỉnh hoặc reconciliation được phê duyệt. Một chênh lệch chưa rõ nguyên nhân là trường hợp cần đánh dấu **chưa hoàn thành kiểm soát**.

### 6.4. Phân biệt giao dịch bên ngoài

Nếu CU_A bán dịch vụ **90 USD** cho **khách hàng X không thuộc G_CORP**, phải thu/doanh thu này **không** là giao dịch nội bộ của G_CORP. Không được gán partner CU_B chỉ vì cả X và B cùng là khách hàng của A, cũng không loại 90 USD khỏi doanh thu tập đoàn. Nếu bút toán đã bị gán nhầm partner CU_B, kết quả loại trừ có thể sai dù tổng doanh thu FI của A là đúng. Cần sửa nguồn/mapping partner theo quy trình và chạy lại các bước liên quan.

## 7. Phạm vi group thay đổi theo thời gian và phương pháp hợp nhất

### 7.1. Không kiểm chứng membership bằng danh sách tĩnh

Giả sử CU_C được mua vào giữa năm hoặc CU_B bị bán đi. Một báo cáo **G_CORP kỳ 02/2027** có thể có tập đơn vị khác báo cáo **kỳ 09/2027**. Khi đối chiếu, cần giữ **consolidation version, fiscal year/period, consolidation group, consolidation unit, effective dates, consolidation method và ownership information**. Những yêu cầu về ngày bắt đầu kết hợp kết quả, thời điểm không còn kiểm soát và xử lý các giao dịch chuyển tiếp phụ thuộc chính sách kế toán.

### 7.2. Không lấy tỷ lệ sở hữu thay mọi quy tắc

Giả sử một công ty được tập đoàn kiểm soát với **80% sở hữu**. Trong mô hình hợp nhất toàn bộ, nhóm có thể đưa vào **100% doanh thu, tài sản và nợ phải trả** của công ty đó, đồng thời ghi nhận **NCI** theo quy định. Ngược lại, với khoản đầu tư chỉ có ảnh hưởng đáng kể, phương pháp phù hợp có thể là **equity method**. Các ví dụ này chỉ giải thích tại sao **percentage ownership, method of consolidation và percentage of consolidation** phải được kiểm tra riêng.

Không dùng công thức “AR 100 × 80% = loại 80” cho mọi tình huống. Việc loại trừ đối ứng và phân bổ lợi ích thuộc quyền sở hữu phải bám vào **phương pháp, cấu hình consolidation of investments, các quy tắc elimination và chính sách kế toán** được phê duyệt.

### 7.3. Nhóm con và giao dịch qua ranh giới

Giả sử **G_SUB** chỉ chứa CU_A và CU_B, còn **G_CORP** chứa G_SUB và CU_C. Một giao dịch **CU_A với CU_C** có thể là giao dịch với đơn vị **ngoài G_SUB** nhưng **nội bộ G_CORP**. Do vậy, trạng thái “internal/external” không chỉ là thuộc tính cố định của chứng từ hoặc mã partner; nó phụ thuộc **phạm vi group đang báo cáo**. Một hệ thống báo cáo cần xác định đúng scope ở mỗi mức nhóm và tránh thực hiện loại trừ hai lần khi tổng hợp từ subgroup lên group cha theo thiết kế.

## 8. Quy trình đối chiếu tổ chức và đối tác nội bộ

### Bước 1 — Xác định mục đích, scope và thời điểm

Ghi **consolidation group, consolidation version, fiscal year, period, group currency** và phương pháp báo cáo. Xác minh danh sách **consolidation units có hiệu lực**, subgroup, ownership, consolidation method và ngày bắt đầu/kết thúc áp dụng. Nếu báo cáo lấy cùng lúc actual và plan, hoặc version/kỳ khác nhau, số liệu khác là điều có thể dự kiến; không gọi đó là lỗi IC trước khi điều chỉnh phạm vi.

### Bước 2 — Xác nhận chủ sở hữu số liệu nguồn

Với đơn vị có FI tích hợp, truy **company code, ledger, fiscal period, G/L, business partner/trading partner, document/item, amount và currency**. Với đơn vị nhận dữ liệu upload, truy **file/batch, đơn vị gửi, version, kỳ, FS item và partner**. Một báo cáo của CU_C có thể hoàn toàn hợp lệ dù không tìm thấy company code của CU_C trong hệ thống nguồn SAP hiện tại.

### Bước 3 — Kiểm tra mapping company code và FS item

So số dư FI nguồn với số đã được **release/thu thập theo CU**. Với mỗi loại tài khoản, đối chiếu G/L → FS item, số dư đầu kỳ, phát sinh, sign, subitem và phương pháp chuyển đổi. Không chỉ so net total của CU: một khoản nội bộ chuyển nhầm sang FS item bên ngoài có thể khiến tổng tài sản không đổi nhưng loại trừ sai.

### Bước 4 — Xác minh partner ở từng dòng

Lấy các dòng thuộc phạm vi giao dịch nội bộ từ dữ liệu nguồn, kiểm tra trading partner hoặc định danh đối tác, sau đó so với **partner CU** đã được gán. Cần xác minh:

- Bên ghi nhận (CU) và bên đối ứng (partner CU) có bị đảo không.
- Partner có tồn tại và thuộc phạm vi hợp nhất đang xét trong kỳ hay không.
- Có dòng nội bộ **thiếu partner**, gán partner external thành internal hoặc gán nhầm CU không.
- Các breakdown/currency/items yêu cầu partner có được cung cấp đủ không.

Một định danh đối tác trên dữ liệu nguồn **không đủ** để chứng minh quan hệ thuộc cùng tập đoàn nếu company đã thoái vốn hoặc partner nằm ngoài nhóm đang báo cáo.

### Bước 5 — Đối chiếu hai chiều theo cặp đơn vị

Lập bảng giao dịch **CU_A ↔ CU_B**. Với mỗi loại FS item (AR/AP, revenue/expense, loan, interest, dividend, inventory profit theo thiết kế), xác định:

1. Dòng của **CU_A**, partner **CU_B**, đúng FS item, amount và group currency.
2. Dòng tương ứng của **CU_B**, partner **CU_A**, đúng FS item đối ứng.
3. Chênh lệch theo số tiền cùng currency, kỳ và loại giao dịch, có lưu chứng từ gốc.
4. Nguyên nhân chênh gồm **cutoff, kỳ, chứng từ thiếu, tỷ giá, partner mapping, FS item, credit memo hoặc sign**.

Nếu sử dụng tính năng **Intercompany Matching and Reconciliation (ICMR)**, cần xác định phạm vi và quy tắc matching so với quy trình eliminations Group Reporting. ICMR có thể hỗ trợ đối chiếu sớm; **việc match thành công** không tự bảo đảm đã có **consolidation journal elimination** hợp lệ, và báo cáo elimination không thay thế kiểm tra chứng từ FI nguồn.

### Bước 6 — Kiểm tra chuyển đổi tiền tệ

Nếu CU_A có **local currency VND**, CU_B có **local currency USD** nhưng G_CORP báo cáo bằng **EUR**, phải so tại một currency basis được quy định và phân loại chênh do quy đổi, ngày tỷ giá, balance sheet/P&L translation rules và currency translation differences. Một khoản IC có thể khớp ở transaction currency nhưng chưa khớp ở group currency do thời điểm hoặc phương pháp dịch số dư; không ép hai giá trị local currency phải bằng nhau về số học.

### Bước 7 — Thực thi và xác minh tác vụ hợp nhất

Khi số liệu nguồn/mapping đã hợp lệ, thực hiện các tác vụ được phân quyền theo thiết kế: data validation, currency translation, intercompany matching/elimination, consolidation of investments và các điều chỉnh phù hợp. Kiểm tra **run log, trạng thái task, consolidation journal entry, FS item, CU/partner, currency, group và kỳ**. Nếu cần sửa dữ liệu nguồn hoặc tải lại số liệu, phải xác định các bước downstream cần chạy lại; không chèn manual group journal chỉ để che chứng từ nguồn sai mà không có phê duyệt.

### Bước 8 — Đọc báo cáo theo ba lớp

| Lớp | Nội dung | Câu hỏi |
| --- | --- | --- |
| **Local/source data** | Số nguồn của các CU trước điều chỉnh hợp nhất | Company code và CU đã được liên kết đúng chưa? |
| **Group adjustments/eliminations** | Các bút toán điều chỉnh và loại trừ theo group | Giao dịch nội bộ nào được xử lý, bằng chứng và rule nào? |
| **Consolidated results** | Kết quả cuối của consolidation group | Báo cáo chỉ còn ảnh hưởng kinh tế với bên ngoài và các khoản nội bộ chưa giải quyết được trình bày đúng? |

Không cộng **local data + group result**; group result thường đã bao gồm local data và các điều chỉnh của chính phạm vi. Với báo cáo có nhiều version hoặc subgroup, lưu chính xác cấu hình chọn dữ liệu để tránh cộng trùng.

## 9. Các tình huống sai lệch thường gặp

| Hiện tượng | Nguyên nhân cần xem | Cách kiểm chứng và khắc phục |
| --- | --- | --- |
| Có FI tại A100 nhưng CU_A không có số | Mapping company code, release task, kỳ/version, G/L → FS item | Truy document/item và run log; sửa mapping hoặc luồng release theo phê duyệt |
| CU_C không xuất hiện trong báo cáo G_CORP | Chưa thuộc group kỳ này, chưa upload hoặc validation bị chặn | Xem membership và hiệu lực, batch upload, Data Monitor |
| CU_A báo doanh thu nội bộ nhưng partner trống | Trading partner trong FI hoặc mapping sang CU thiếu | Mở chứng từ nguồn, business partner master, rule mapping và xử lý dữ liệu |
| Partner hiện CU_C thay vì CU_B | Mã đối tác/ánh xạ sai hoặc đơn vị đã đổi cấu trúc | So pháp nhân đối ứng, effective date, transaction reference |
| AR CU_A 120 và AP CU_B 100 | 20 chưa được B ghi, credit, cutoff, currency hoặc sign sai | Đối chiếu ở cấp chứng từ, không ép elimination bằng cách sửa tổng |
| Tổng của một CU đúng nhưng IC eliminations thiếu | G/L map sai FS item, thiếu partner breakdown hoặc task/rule chưa chạy | So FS item, partner, consolidation monitor và journal |
| Doanh thu bên ngoài bị loại trừ | External customer bị gán nhầm partner internal | Kiểm tra khách hàng/contract/trading partner và sửa dữ liệu/mapping |
| Cuối kỳ trước thuộc group, kỳ này không | Acquisition/disposal, hiệu lực membership hoặc version khác | Kiểm tra group hierarchy và sự kiện sở hữu theo kỳ |
| Cùng CU có hai bộ số tiền | FI release bị cộng thêm upload, duplicate batch hoặc source type | Xác minh batch/source status và xử lý dữ liệu trùng có kiểm soát |
| Hai đối ứng khớp USD nhưng không khớp EUR | Currency translation rate/date/method hoặc rounding | So translation configuration, rates, group currency amounts |
| Group tổng hợp dư NCI hoặc loại trừ sai tỷ lệ | Ownership/method thay đổi nhưng thông tin chưa cập nhật | Xem scope, method, sở hữu và kết quả consolidation of investments |
| FI đã điều chỉnh nhưng group chưa đổi | Source chưa release lại hoặc bước group chưa chạy lại | Truy delta, monitor task, document status, làm mới số đã được phê duyệt |
| Báo cáo subgroup cộng lên group cha bị nhân đôi | Dùng nhầm nguồn tổng hợp hoặc logic multi-group | Kiểm tra mức group, source type và loại journal; xử lý theo thiết kế |

**Phương pháp khoanh vùng:** Nếu **số FI đúng nhưng số CU sai**, ưu tiên release/mapping/FS item. Nếu **số CU đúng nhưng cặp IC sai**, ưu tiên partner, document references, kỳ và currency. Nếu **cặp IC đúng nhưng kết quả group sai**, ưu tiên group scope, rules, task logs và consolidation journals. Nếu **số liệu đều đúng mà báo cáo tổng sai**, kiểm tra layout/filter, subgroup và version trước khi post thêm bút toán.

## 10. Bài thực hành: nhận diện đơn vị và đối tác nội bộ

### 10.1. Tình huống độc lập

Một nhóm báo cáo giả lập **G_TEST** trong kỳ **06/2027** có hai consolidation units **CU_D** và **CU_E**, đều được hợp nhất toàn bộ; giả định có công ty tương ứng trong ERP:

- **Company code D100 → CU_D**, **company code E200 → CU_E**. Hai đơn vị cùng dùng currency **VND**, không có chênh lệch tỷ giá, thuế hay lãi chưa thực hiện trong tồn kho.
- Công ty D ghi nhận **phải thu nội bộ CU_E = 300 triệu VND** và **doanh thu dịch vụ nội bộ CU_E = 300 triệu VND**.
- Công ty E ghi nhận **phải trả nội bộ CU_D = 270 triệu VND** và **chi phí dịch vụ nội bộ CU_D = 270 triệu VND**.
- D còn có **phải thu bên ngoài 150 triệu VND** từ khách hàng X không thuộc G_TEST; trên dòng này **không gán partner CU_E**.
- Sau khi kiểm tra chứng từ, thấy E chưa ghi nhận hóa đơn/phần dịch vụ trị giá **30 triệu VND** mà D đã ghi trong kỳ; bộ phận kế toán chưa xác nhận điều chỉnh cutoff phù hợp.

**Yêu cầu:**

1. Xác định ai là **bên ghi sổ company code**, ai là **consolidation unit**, và ai là **partner unit** trên dòng phải thu 300 triệu của D.
2. Chỉ ra **consolidation group** cần báo cáo và cặp đối ứng cần so.
3. Tính **chênh lệch AR/AP nội bộ** và nêu lý do chưa được tự loại trừ toàn bộ.
4. Khoản **phải thu ngoài nhóm 150 triệu** có bị loại trừ không?
5. Cần hoàn thành việc gì để chốt hồ sơ đối chiếu và chạy các bước hợp nhất theo quy trình?

### 10.2. Tự đối chiếu đáp án

| Câu hỏi | Kết quả / diễn giải |
| --- | --- |
| Bên ghi sổ | **D100** hạch toán khoản phải thu; **E200** hạch toán khoản phải trả |
| Consolidation unit mang khoản phải thu | **CU_D**; khoản phải trả thuộc **CU_E** |
| Partner unit của dòng phải thu CU_D | **CU_E**; trên dòng AP CU_E, partner phải là **CU_D** |
| Group xét loại trừ | **G_TEST**, với kỳ/version và membership hợp lệ |
| Chênh đối ứng | **300 − 270 = 30 triệu VND** chưa đối chiếu khớp |
| Phần đã có đối ứng hai bên | **270 triệu VND** trong dữ liệu hiện có, nhưng cách xử lý elimination phải theo quy tắc và phê duyệt |
| Phải thu khách hàng X | **150 triệu VND không loại trừ nội bộ** vì X nằm ngoài group |

Không tự tăng AP/expense của E hoặc xóa 30 triệu AR/revenue của D chỉ để số khớp. Trước hết phải kiểm tra **hóa đơn, thời điểm cung cấp dịch vụ, ghi nhận doanh thu/chi phí, cutoff policy và chứng từ sau kỳ**. Sau khi hai bên thống nhất xử lý và số nguồn đã được update/release, mới kiểm chứng kết quả matching và các bút toán elimination được tạo đúng **consolidation group, kỳ, FS item và currency**.

Nếu D100 hoặc E200 được đổi ánh xạ sang consolidation unit khác từ kỳ sau, **không sử dụng mapping mới để viết lại dữ liệu lịch sử** nếu không có thiết kế tái trình bày được phê duyệt. Khi so kỳ phải giữ bản cấu trúc tổ chức và effective dates tương ứng.

## 11. Bộ kiểm thử nghiệp vụ/UAT

Chuẩn bị **company codes, consolidation units, group structure, ownership, FS items, partner mapping, một số chứng từ FI và dữ liệu upload** trên môi trường kiểm thử. Các ca dưới đây mô tả kết quả nghiệp vụ; tên task/app và cách ghi journal phải tuân theo bản SAP và cấu hình thực tế.

| Mã ca | Thiết lập/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| GRP-01 | A100 map CU_A, B200 map CU_B, release FI hợp lệ | Số liệu vào đúng CU và FS item, có reference nguồn |
| GRP-02 | CU_C gửi dữ liệu từ hệ thống ngoài qua upload | CU_C có số trong Group Reporting dù không có company code trên FI source |
| GRP-03 | G_CORP gồm CU_A, CU_B, CU_C trong một kỳ | Báo cáo scope đúng thành viên và tránh cộng trùng |
| GRP-04 | Thay đổi membership giữa hai kỳ hợp lệ | Group chỉ dùng units/ownership/method có hiệu lực ở mỗi kỳ |
| GRP-05 | FI AR A100 có trading partner B, map đúng | Dòng CU_A mang partner **CU_B**, không bị chuyển chủ báo cáo sang CU_B |
| GRP-06 | AP B200 có trading partner A, map đúng | Dòng CU_B mang partner **CU_A** để đối chiếu với AR CU_A |
| GRP-07 | Dòng FI nội bộ thiếu trading partner | Validation/matching phát hiện hoặc khoanh vùng dòng thiếu, không ngầm coi external |
| GRP-08 | External customer X không nằm trong scope | Dòng external không bị nhận là partner CU_B hoặc loại trừ nhầm |
| GRP-09 | G/L nội bộ map sai FS item bên ngoài | Phát hiện sai FS item dù tổng số CU có thể giữ nguyên |
| GRP-10 | AR/AP 100 USD hai bên cùng kỳ | Cặp được đối chiếu; elimination công nợ theo quy tắc được phê duyệt |
| GRP-11 | Revenue/expense 100 USD của dịch vụ nội bộ | Có loại trừ doanh thu/chi phí hợp lệ ở group, sổ FI hai công ty còn nguyên |
| GRP-12 | AR CU_A 120 USD, AP CU_B 100 USD | Chênh 20 USD được nêu rõ; xử lý theo matching/tolerance, không ép bằng journal tùy tiện |
| GRP-13 | CU_A/VND, CU_B/USD, group currency EUR | Currency translation đúng rule; giải thích chênh group currency giữa cặp |
| GRP-14 | Công ty có 80% sở hữu nhưng được hợp nhất toàn bộ | Kiểm tra method, consolidation scope và NCI; không dùng nhân 80% cho mọi dòng |
| GRP-15 | Đơn vị được xử lý theo equity method nếu phạm vi yêu cầu | Không cộng toàn bộ doanh thu/tài sản như công ty con hợp nhất toàn bộ |
| GRP-16 | G_SUB chứa A/B, G_CORP chứa thêm C; phát sinh A–C | Phân biệt giao dịch external đối với subgroup và internal đối với group cha theo thiết kế |
| GRP-17 | Cùng số CU được FI release và upload lại trong một version/kỳ | Có kiểm soát nhận diện duplicate source, không nhân đôi |
| GRP-18 | Chỉnh sửa/reverse FI sau khi đã chạy consolidation | Delta/source được cập nhật, task cần thiết được chạy lại; báo cáo cuối và journals khớp |
| GRP-19 | Một bên ghi kỳ 06, bên kia ghi kỳ 07 | Chênh cutoff được giải thích bằng chứng từ; không tạo đối ứng giả vào 06 |
| GRP-20 | Consolidation task thất bại do thiếu partner/FS item | Log chỉ rõ lỗi; sau sửa dữ liệu, kết quả và trạng thái run được kiểm chứng |

**Tiêu chí nghiệm thu:** (1) một dòng được truy về đúng **company code hoặc nguồn upload**; (2) số liệu hiện dưới đúng **consolidation unit**; (3) **consolidation group, scope, method và kỳ** đúng; (4) partner unit phản ánh **bên đối ứng thật**; (5) các cặp IC có bằng chứng matching; (6) group journals và consolidated balance giải thích được; (7) không đếm trùng dữ liệu nguồn hoặc bút toán hợp nhất; (8) mọi sai lệch có owner và quyết định xử lý.

## 12. Checklist khi kiểm chứng Group Reporting

- [ ] Xác định rõ **group, version, fiscal period, group currency** và quy tắc báo cáo áp dụng.
- [ ] Kiểm tra danh sách **consolidation units**, subgroup, ownership, consolidation methods và effective dates.
- [ ] Ghi mapping **company code → CU** với nguồn FI tích hợp; tách các CUs nhận **upload/collection**.
- [ ] Đối chiếu **G/L → FS item**, subitem/movement và các breakdown bắt buộc.
- [ ] Với giao dịch nội bộ, kiểm chứng **trading partner/source counterpart → partner CU**; phân biệt đúng bên ghi nhận và bên đối ứng.
- [ ] Xác minh **partner CU có trong scope của group đang báo cáo** tại kỳ xử lý; đối tác ngoài scope phải được phân loại phù hợp.
- [ ] Đối chiếu **AR ↔ AP**, **revenue ↔ expense** và các cặp khác theo nguyên tắc kế toán, cùng currency/kỳ.
- [ ] Phân tích mismatch theo chứng từ, cutoff, sign, tax, currency, FS item, partner và reversal.
- [ ] Đọc **Data Monitor/Consolidation Monitor** hoặc công cụ tương ứng: task completion, source status, currency translation, journals, errors.
- [ ] Phân biệt số nguồn, bút toán điều chỉnh/loại trừ và số sau hợp nhất, tránh cộng hai lần.
- [ ] Kiểm tra NCI, consolidation method và consolidation of investments khi có thay đổi sở hữu.
- [ ] Lưu bằng chứng **đối tượng nguồn → CU → partner → group → elimination journal → consolidated report**, xác định người duyệt và xử lý mọi chênh lệch.

**Nguyên tắc cốt lõi:** **Company code** là nơi chứng từ FI phát sinh; **consolidation unit** là đơn vị mang số lên báo cáo tập đoàn; **consolidation group** xác định phạm vi và phương pháp hợp nhất; **partner unit** xác định đối tác trên **một dòng giao dịch hoặc số dư**. Chỉ khi kiểm tra đúng **cả bốn đối tượng, FS item, kỳ và tiền tệ**, nhóm SAP Functional mới có thể phân biệt **nguồn dữ liệu sai, mapping sai, chênh lệch nội bộ chưa khớp và bút toán hợp nhất chưa hoàn tất**.



