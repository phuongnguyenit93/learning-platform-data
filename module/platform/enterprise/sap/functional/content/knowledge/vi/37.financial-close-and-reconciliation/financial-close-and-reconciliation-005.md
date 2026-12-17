# Hoàn tất khấu hao, phân bổ chi phí và quyết toán các đối tượng liên quan

## 1. Vì sao ba công việc này phải được kiểm tra cùng nhau?

Trong kỳ khóa sổ, bộ phận tài chính có thể đã ghi đầy đủ hóa đơn và chứng từ kho nhưng chi phí cuối cùng của bộ phận, dự án và lệnh sản xuất vẫn **chưa phản ánh đầy đủ**. Nguyên nhân thường là **khấu hao tài sản cố định (Asset Accounting/FI-AA)** chưa được ghi nhận, **phân bổ chi phí (Controlling/CO allocations)** chưa chạy hoặc **quyết toán/settlement** đối tượng tập hợp chi phí chưa hoàn tất. Nếu chốt báo cáo trước khi xử lý các bước này, chi phí, tài sản, WIP, giá thành và kết quả kinh doanh có thể sai kỳ hoặc sai đối tượng.

Bài này thuộc chương **Đối chiếu và khóa sổ** của năng lực **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là cách một chuyên viên SAP Functional **tổ chức, kiểm tra và truy vết** khấu hao, phân bổ và quyết toán cuối kỳ trên SAP ERP hoặc SAP S/4HANA.

Sau bài học, người học có thể:

1. Xác định dữ liệu đầu vào, thứ tự phụ thuộc, người chịu trách nhiệm và điều kiện hoàn tất khóa sổ.
2. Phân biệt **khấu hao dự kiến (planned depreciation)** với **khấu hao đã ghi sổ (posted depreciation)** theo kỳ, sổ/ledger và depreciation area.
3. Kiểm chứng **distribution, assessment, activity allocation** và căn cứ phân bổ; đối chiếu số ở sender/receiver.
4. Phân biệt **phân bổ chi phí giữa đối tượng CO** với **settlement** của internal order, WBS, maintenance/production order và khoản đầu tư dở dang.
5. Đối chiếu các số liệu phát sinh FI-AA–FI/CO–MM–PP–PS/PM, xử lý ngoại lệ và chỉ đề nghị khóa kỳ khi có bằng chứng đầy đủ.

> **Lưu ý triển khai:** Ở SAP S/4HANA, dữ liệu kế toán FI và nhiều bút toán CO được ghi trong **Universal Journal**; một số chức năng cổ điển có thể được thay bằng **Fiori apps, Universal Allocation, event-based processing** hoặc quy trình khác theo release/scope. Mã giao dịch dưới đây chỉ để nhận diện nhóm chức năng quen thuộc. Ngày tính khấu hao, xử lý kết quả phân bổ, WIP và kết chuyển phụ thuộc **cấu hình, ledger, company code, accounting principle, chính sách kế toán** của doanh nghiệp.

## 2. Khái niệm và ranh giới nghiệp vụ

| Khái niệm | Chức năng | Kết quả cần xác minh |
|---|---|---|
| **Depreciation calculation** | Tính chi phí khấu hao theo giá trị, thời gian, phương pháp và area | Giá trị dự kiến ở asset và theo kỳ |
| **Depreciation posting** | Ghi chứng từ khấu hao vào sổ kế toán | G/L khấu hao, khấu hao lũy kế, cost center/đối tượng nhận và ledger |
| **Distribution** | Phân bổ chi phí đã phát sinh từ sender sang receiver theo cơ sở phù hợp, thường giữ được thông tin loại tài khoản chi phí gốc | Chi phí sender giảm/được credit và receiver tăng; tổng vẫn cân |
| **Assessment** | Phân bổ theo cycle sử dụng tài khoản chi phí thứ cấp/assessment G/L tùy mô hình | Truy được sender, receiver, allocation rule và bút toán đánh giá |
| **Activity allocation** | Tính và chuyển chi phí theo lượng hoạt động (giờ máy, giờ nhân công...) và đơn giá | Activity quantity, rate, cost center gửi và đối tượng nhận |
| **Periodic reposting** | Điều chỉnh/di chuyển chi phí theo định kỳ giữa các đối tượng CO theo quy tắc | Tham chiếu khoản mục gốc, amount và đích đúng |
| **Settlement** | Quyết toán chi phí có thể quyết toán của **đối tượng tích lũy**, chẳng hạn internal order, WBS hoặc production order, đến receiver theo rule | Settlement document, sender/receiver, amount, cost element/G/L và residual hợp lệ |
| **Work in Process (WIP)** | Giá trị chi phí dở dang theo phương pháp đánh giá và trạng thái đối tượng | WIP calculation/posting hoặc event-based postings phù hợp |
| **Variance calculation** | Xác định chênh lệch giữa chi phí thực tế và chuẩn/giá trị định mức theo quy tắc | Nguồn gốc variance, category, kỳ và hạch toán |
| **Period lock/close** | Kiểm soát quyền ghi nhận sau khi hoàn tất kết toán | Kỳ được hạn chế ghi sổ, chứng từ cuối kỳ truy vết được |

**Phân biệt hai động từ “phân bổ” và “quyết toán”:** phân bổ thường là chuyển/tập hợp chi phí giữa cost center hoặc các đối tượng nhận nhằm thể hiện đúng nơi sử dụng nguồn lực; settlement là bước chuyển chi phí có thể quyết toán của **một đối tượng tập hợp chi phí** sang receiver hợp lệ theo settlement profile/rule. Một đối tượng có thể trải qua cả hai bước theo đúng thứ tự, nhưng **chạy assessment không tự hoàn thành settlement của internal order hay production order**.

### 2.1. Đối tượng gửi và đối tượng nhận

| Nguồn phát sinh | Receiver có thể gặp | Kiểm soát quan trọng |
|---|---|---|
| Tài sản cố định | Cost center, internal order hoặc đối tượng CO liên quan theo cấu hình | Phân bổ chi phí khấu hao đúng kỳ và đúng nơi sử dụng tài sản |
| Cost center dùng chung | Cost center sản xuất, bán hàng, quản trị, đối tượng CO khác tùy cycle | Allocation rule, tracking factor, tỷ lệ/số lượng có tổng hợp lý |
| Internal order chi phí | Cost center, G/L, profitability segment hoặc receiver khác được cho phép | Settlement profile/rule, loại chi phí và thời điểm kết thúc |
| Internal order/WBS đầu tư | Asset under Construction (AuC), tài sản cuối cùng qua luồng phù hợp | Khoản nào được vốn hóa, ngày hiệu lực và nguyên giá |
| Production order | WIP/variance/price difference/đối tượng nhận theo cấu hình | Goods movements, confirmations, trạng thái order và chu trình period-end |
| Maintenance order | Cost center, fixed asset, internal order hoặc đối tượng nhận được phép | Chi phí bảo trì được ghi vào chi phí hay vốn hóa theo chính sách |

**Không giả định tất cả order đều phải có residual bằng 0 sau mỗi kỳ.** Internal order tích lũy có thể settle một phần; WBS dài hạn có thể còn chi phí dở dang; production order đang thực hiện có thể cần ghi WIP theo phương pháp được thiết kế. Chỉ so dư cuối với **chính sách và trạng thái nghiệp vụ** tương ứng.

## 3. Kiểm soát chuẩn bị khóa sổ

### 3.1. Chốt phạm vi và lịch

Trước khi chạy bất kỳ chương trình period-end nào, người điều phối cần xác định **company code, controlling area, fiscal year/period, posting date, ledger, depreciation areas, currency, cost centers, order types, plants** và phiên bản hệ thống. Các đơn vị thuộc nhiều công ty/ledger có thể dùng lịch close khác nhau.

Ví dụ một lịch **minh họa** cho kỳ tháng M; mốc D là ngày hoàn tất dự kiến của kỳ, không phải mốc mặc định SAP:

| Mốc | Công việc | Đầu ra/điểm khóa |
|---|---|---|
| D−5 | Kiểm tra master data, kỳ kế toán, chứng từ AP/AR/MM/PP/PM/PS | Danh sách chứng từ và sai lệch còn mở |
| D−4 | Đối soát tài sản tăng/giảm/điều chuyển và các giao dịch đầu tư | Asset reconciliation, danh sách tài sản bắt đầu/đổi khấu hao |
| D−3 | Mô phỏng và **post khấu hao** cho các area/ledger phù hợp | Chứng từ FI-AA/FI, tổng khấu hao theo đối tượng |
| D−2 | Kiểm tra chi phí nguồn, **chạy phân bổ CO** theo thứ tự chu kỳ | Log allocation, sender/receiver, lượng và số tiền |
| D−1 | Chạy/kiểm tra **overhead, WIP, variance, settlement** theo loại đối tượng | Order/WBS settlement log, residual và accounting impact |
| D0 | Đối soát liên phân hệ, duyệt ngoại lệ và khóa kỳ | Biên bản close, kết quả đối soát, owner ký nhận |

Thứ tự trên là **khung quản trị**. Nếu một phân bổ nội bộ tạo thêm chi phí cho một đối tượng phải settle, nên chạy phân bổ **trước** settlement; nếu nghiệp vụ có tính phụ thuộc vòng hoặc xử lý event-based, phải dùng dependency chain đã được thiết kế và kiểm thử. Không tự chạy lại tất cả job vì một lỗi nhỏ nếu có nguy cơ ghi trùng hoặc phá thứ tự.

### 3.2. Dữ liệu chủ và cấu hình bắt buộc

| Vùng | Thông tin phải xác minh | Sai sót điển hình |
|---|---|---|
| **FI-AA** | Asset master, asset class, capitalization date, depreciation start date, useful life, depreciation key, depreciation areas, cost center/time dependency | Asset đã sử dụng nhưng thiếu depreciation start; thời gian sử dụng sai |
| **FI/ledger** | Company code, chart of accounts, G/L khấu hao và khấu hao lũy kế, posting periods, ledger/valuation | Post sai kỳ, sai ledger hoặc tài khoản |
| **CO** | Controlling area, cost center validity, profit center/segment, primary/secondary cost accounts | Receiver hết hiệu lực hoặc thiếu cost center |
| **Allocation cycle** | Sender, receiver, segment, tỷ lệ hoặc tracing factor, version/period và thứ tự cycle | Chia sai tỷ lệ, bỏ receiver, dùng mẫu số bằng 0 |
| **Internal order/WBS** | Order/WBS status, settlement profile, settlement rule, receiver category, validity period, tỷ lệ hoặc số tiền | Thiếu rule hoặc gán nhầm receiver |
| **Production/maintenance** | Order status, GI/GR/confirmation, chi phí thực tế, costing/WIP/variance method | Settle khi chưa đánh giá WIP/variance theo yêu cầu |
| **AuC/fixed asset** | Asset class, investment profile, cấu hình AuC/receiver, chính sách vốn hóa | Chi phí vận hành bị vốn hóa không đúng hoặc chi phí đủ điều kiện chưa vào AuC |
| **Tích hợp** | Job schedule, document interface, log, posting period và số chứng từ liên phân hệ | Nguồn chưa post nhưng downstream đã chạy |

**Điểm cắt dữ liệu:** không chốt khấu hao khi còn chứng từ vốn hóa hoặc retire tài sản của kỳ chưa xử lý; không chạy phân bổ khi các cost center còn thiếu nguồn chi phí; không kết luận order đã settle nếu settlements thực tế chưa post.

### 3.3. Phân chia trách nhiệm

| Vai trò | Trách nhiệm và bằng chứng |
|---|---|
| **FI-AA** | Duyệt danh sách asset tăng/giảm, thiết lập khấu hao, kiểm tra run log và FI docs |
| **CO controller** | Chốt tập sender/receiver, cycle, tracing factors, đối soát tổng phân bổ và residual |
| **PP/MM/PM/PS key users** | Hoàn tất chứng từ GI/GR, confirmation, hoạt động bảo trì, costs của WBS/order |
| **FI–GL** | Kiểm soát posting period, tài khoản, valuation/ledger/currency và đối soát Trial Balance |
| **Người duyệt close** | Xác nhận ngoại lệ trọng yếu, ký bảng đối soát và điều kiện khóa kỳ |
| **IT/Basis hoặc integration owner** | Kiểm tra job, queue và lỗi kỹ thuật khi có, không tự suy giá trị nghiệp vụ |

## 4. Chuỗi phụ thuộc giữa các bước khóa sổ

~~~mermaid
flowchart TD
    A[Chốt chứng từ nguồn: AP/MM/PP/PM/PS và master data] --> B[Kiểm tra tài sản và biến động]
    B --> C[Mô phỏng rồi post khấu hao FI-AA]
    A --> D[Đối soát chi phí nguồn trên cost center / order / WBS]
    C --> D
    D --> E[Distribution / assessment / activity allocation]
    E --> F{Đối tượng cần xử lý cuối kỳ?}
    F -->|Internal order / WBS| G[Kiểm tra rule và settle]
    F -->|Production order| H[WIP / variance theo chính sách rồi settle]
    F -->|Không| I[Đối soát cost center và FI]
    G --> J[Kiểm tra receiver, AuC/G-L và số dư]
    H --> J
    I --> K[Đối soát FI-AA–CO–GL–đối tượng thực thi]
    J --> K
    K --> L{Sai lệch hoặc chứng từ lỗi?}
    L -->|Có| M[Truy nguyên, sửa đúng chứng từ hoặc rule, chạy lại có kiểm soát]
    M --> K
    L -->|Không| N[Duyệt close, hạn chế ghi sổ kỳ]
~~~

Hai luồng từ tài sản và chứng từ vận hành có thể được chuẩn bị song song; **bút toán khấu hao phải sẵn sàng trước khi tính phân bổ** nếu khấu hao là một phần của chi phí phân bổ. Ví dụ máy sản xuất ghi khấu hao vào cost center dịch vụ rồi cost center này được assessment xuống các cost centers nhận; chạy assessment trước sẽ bỏ sót phần chi phí khấu hao.

## 5. Hoàn tất khấu hao FI-AA

### 5.1. Phân biệt dự kiến và đã ghi sổ

**Planned depreciation** là giá trị hệ thống tính theo asset master và biến động có hiệu lực; số này có thể được hiển thị trong dự báo hoặc báo cáo asset nhưng **chưa chứng minh có FI posting** cho kỳ đang xét. **Posted depreciation** phải được kiểm chứng bằng chứng từ hạch toán và dòng G/L/asset cho ledger, area và kỳ liên quan.

Trong SAP GUI truyền thống, có thể gặp **AFAB** cho depreciation posting run và các công cụ xem asset như **AW01N**; ở SAP S/4HANA có app Fiori và job tương ứng. Cần xác nhận đúng chức năng thực tế đang dùng, không dựa vào việc một mã giao dịch tồn tại để kết luận khả năng ledger/area cụ thể đã post.

### 5.2. Chuẩn bị và chạy

1. **Chốt asset movements của kỳ:** acquisition, capitalization, transfer, asset sale/retirement, partial retirement, write-up/impairment theo chính sách; đối chiếu asset subledger với chứng từ FI/MM/PS đầu vào.
2. **Kiểm tra thông số khấu hao:** depreciation key, useful life/remaining life, depreciation start date, area, planned ordinary/unplanned depreciation, cost center/time-dependent assignment và các thay đổi trong kỳ.
3. **Mô phỏng/kiểm tra dự kiến:** lấy bảng giá trị theo asset/asset class/period/ledger, phân tích outliers: khấu hao bằng 0 bất thường, số âm, tăng đột ngột hoặc post vào cost center sai.
4. **Chạy posting run theo quy trình được cấu hình:** theo đúng fiscal year/period, company code, ledger/depreciation area, posting date và mode phù hợp. Kiểm tra job/message log, số tài sản xử lý thành công/thất bại.
5. **Đối soát sau ghi:** số lượng và tổng tiền asset planned vs posted theo phạm vi; chứng từ FI, account assignment (cost center/order), expense G/L, accumulated depreciation G/L; xác nhận không còn lỗi chưa xử lý.
6. **Ghi bằng chứng close:** posting run ID/job log, timestamp, người phụ trách, danh sách ngoại lệ, số chứng từ và bảng reconciliation.

### 5.3. Công thức kiểm tra định lượng

Với **giả định học tập** tài sản A-01 có nguyên giá **240.000.000 VND**, không có residual value, khấu hao đường thẳng trong **60 tháng**, khấu hao đủ trọn tháng và không có thay đổi giá trị:

~~~text
Monthly depreciation = 240.000.000 / 60 = 4.000.000 VND
Giá trị khấu hao 3 tháng đầu = 3 × 4.000.000 = 12.000.000 VND
Giá trị còn lại sau 3 tháng = 240.000.000 - 12.000.000 = 228.000.000 VND
~~~

Nếu tài sản bắt đầu khấu hao từ tháng 01 năm giả định, ở kỳ tháng 03 chi phí khấu hao kỳ là **4.000.000 VND** và khấu hao lũy kế đến cuối tháng 03 là **12.000.000 VND**, **chỉ khi cả ba kỳ đã được ghi đúng**. Một bút toán khấu hao thường được diễn giải giản lược:

| Nợ (Dr) | Có (Cr) | Số tiền kỳ tháng 03 |
|---|---|---:|
| Chi phí khấu hao (gán cost center phù hợp) | Khấu hao lũy kế TSCĐ | **4.000.000 VND** |

Trong thực tế, lịch khấu hao có thể phụ thuộc ngày bắt đầu tính, quy ước tháng/ngày, useful life, depreciation key, period control, revaluation và area. **Công thức chia đều chỉ phục vụ kiểm tra ví dụ**, không thay thế Asset Accounting calculation.

### 5.4. Đối soát từ sổ tài sản đến tổng hợp

| Cấp | Kiểm tra | Rủi ro thường gặp |
|---|---|---|
| **Asset/subnumber** | Planned/posted depreciation, acquisition value, cumulative depreciation, net book value | Asset chưa bắt đầu khấu hao; area không liên quan bị cộng nhầm |
| **Asset class/area** | Tổng khấu hao theo chính sách và ledger | Trùng số do cộng cả area không post hoặc khác accounting principle |
| **FI G/L** | Depreciation expense và accumulated depreciation; asset reconciliation accounts | Thiếu bút toán, sai G/L hoặc sai posting period |
| **CO object** | Cost center/internal order nhận depreciation cost | Depreciation đúng tổng FI nhưng sai nơi chịu chi phí |
| **Ledger/currency** | Cùng company code, ledger, accounting principle, local currency | Chênh lệch do định giá/currency chứ không phải chứng từ thiếu |

Một số area chỉ phục vụ báo cáo hoặc định giá riêng; không cộng cơ học tất cả depreciation areas rồi so với một G/L ledger. Khi báo cáo G/L có nhiều loại chuyển động, cần lọc đúng dòng khấu hao của kỳ và xử lý adjustments/reversals trước khi kết luận.

## 6. Phân bổ chi phí CO sau khi nguồn chi phí đã đầy đủ

### 6.1. Chọn phương pháp và căn cứ phân bổ

| Phương pháp | Trường hợp thích hợp | Kiểm tra đặc thù |
|---|---|---|
| **Distribution** | Cần phân bổ chi phí theo tài khoản gốc từ cost center dịch vụ sang receivers | Sender/receiver, original account/cost element, tỷ lệ và số dư |
| **Assessment** | Muốn gom chi phí theo nhóm và phân bổ qua assessment account | Assessment G/L, cycle segments, tracing factor, tính hợp lệ receiver |
| **Activity allocation** | Truyền chi phí theo hoạt động định lượng như giờ máy/giờ kỹ thuật | Actual quantity, activity type, rate và giờ được xác nhận |
| **Periodic reposting** | Chuyển các khoản chi phí gốc bị ghi nhận vào đối tượng tạm theo quy tắc kỳ | Original postings, reference, nơi nhận và duplicate prevention |
| **Overhead calculation** | Ghi phí chung theo costing sheet/rule cho order/WBS khi áp dụng | Base amount, overhead rate, đối tượng nhận, thứ tự trước settlement |

Trong **S/4HANA**, nhiều khoản mục chi phí thứ cấp được quản lý như **G/L account thuộc loại secondary cost**, nên không được suy rằng chứng từ CO luôn hoàn toàn tách khỏi FI như một số mô hình cũ. Dù dùng transaction dạng classic (chẳng hạn **KSV5** cho distribution, **KSU5** cho assessment) hay ứng dụng **Universal Allocation**, phải kiểm chứng trên đúng giải pháp đang triển khai.

### 6.2. Định nghĩa cycle và kiểm soát tổng

Một cycle cần khai báo/sử dụng nhất quán **sender**, **receiver(s)**, **segment(s)**, tỷ lệ hoặc cơ sở phân bổ, loại chi phí, kỳ hiệu lực, controlling area và currency. Tracing factor có thể là headcount, diện tích, giờ máy, doanh thu, sản lượng, hoặc fixed percentages được phê duyệt. Không tự dùng tỷ lệ khi không có dữ liệu/bằng chứng tương ứng.

Quy trình đề xuất:

1. **Chụp chi phí sender trước chạy** và kiểm tra nguồn có đủ dữ liệu từ FI/AP, khấu hao, payroll hoặc activity postings liên quan.
2. **Xác minh receiver validity** và tracing factor theo kỳ; kiểm tra mẫu số bằng 0, missing statistical key figures hoặc cost centers hết hiệu lực.
3. **Test run/simulation:** so sánh planned sender cost, amount được phân bổ, tỷ lệ, receiver, rounding và residual theo chính sách.
4. **Post cycle:** lưu job ID, log và accounting/CO document references. Không mặc định test run đã hạch toán.
5. **Readback:** kiểm tra sender credit, receiver debit, lượng hoạt động nếu có, G/L/cost element và tổng phát sinh.
6. **Phân loại residual:** nếu còn số dư, xác định là khoản không thuộc phạm vi phân bổ, rounding hay lỗi cycle; không xóa để làm số bằng 0 cho đẹp.

### 6.3. Kiểm tra conservation

Trong một cycle **phân bổ nội bộ không thay đổi tổng chi phí theo phạm vi đang xét**:

\[
\sum \text{receiver debit}=\sum \text{sender credit}
\]

Nếu không có posting khác, \(\sum \text{chi phí sau phân bổ}\) của tập sender+receiver bằng \(\sum \text{chi phí trước phân bổ}\). Công thức chỉ đúng khi **cùng controlling area/ledger, kỳ, currency, account scope và không đếm hai lần các dòng debit/credit**; các tình huống phân bổ qua công ty hoặc đổi currency cần đánh giá riêng.

Tránh so tổng **gross debit postings** trước và sau khi có cycle, vì số debit của receivers tăng dù sender có credit tương ứng. Phải so **net balance hoặc debit trừ credit** theo chiều chi phí.

## 7. Quyết toán (settlement) các đối tượng liên quan

### 7.1. Settlement không phải thao tác “chuyển hết về zero” cho mọi đối tượng

Settlement được thực hiện với **sender object** và **receiver object** hợp lệ theo **settlement profile, allocation structure, source structure, settlement rule**, trạng thái và kỳ xử lý. Trong SAP GUI truyền thống có thể gặp các chức năng như **KO88** (individual settlement internal order), **CO88** (collective production/process order settlement), **CJ88** (WBS settlement), hoặc các ứng dụng/jobs tương ứng. Tên transaction và khả năng sử dụng thực tế phụ thuộc phiên bản, loại order và cách doanh nghiệp triển khai period-end closing.

| Đối tượng | Vì sao phải xử lý cuối kỳ | Điều kiện và kết quả kiểm chứng |
|---|---|---|
| **Internal order chi phí** | Tập trung chi phí hoạt động, chiến dịch hoặc dự án nội bộ | Rule có receiver hợp lệ; chi phí được settle đúng phần được phép và đúng kỳ |
| **Internal order/WBS đầu tư** | Tập hợp chi phí đủ điều kiện vốn hóa | Settlement đến **Asset under Construction (AuC)** hoặc tài sản nhận theo cơ chế đầu tư |
| **WBS/Project System** | Phân bổ/settle chi phí dự án theo giai đoạn, phân loại đầu tư/chi phí | Kiểm tra WBS status, investment profile, settlement rule và scope chi phí |
| **Production order** | Đánh giá WIP/variance và đối ứng chi phí/giá thành theo trạng thái sản xuất | GI, confirmation, GR, order status, costing/settlement rules phải nhất quán |
| **Maintenance order** | Tập hợp và settle chi phí bảo trì hoặc đầu tư sửa chữa đủ điều kiện | Kiểm tra tính chất expense/capital expenditure, receiver đúng chính sách |

**Receiver không tùy ý:** không phải mọi order đều được phép settle vào bất kỳ G/L/cost center/asset nào. Quy định vốn hóa và account determination phải khớp cấu hình, loại chi phí và hồ sơ nghiệp vụ. Việc một order có trạng thái TECO/Closed **không chứng minh mọi chi phí đã settle**, và việc order còn dư **không tự động có nghĩa hệ thống sai**.

### 7.2. Chứng từ và trạng thái tiền đề

Để làm rõ trường hợp cụ thể:

1. **Internal order/WBS:** kiểm tra loại đối tượng, responsible cost center, settlement profile, settlement rule, percentage/equivalence number, valid-from period, receiver category, status và những posting muộn.
2. **Đối tượng đầu tư:** xác nhận khoản chi phí **đủ điều kiện ghi tăng tài sản**, receiver AuC/final asset, investment profile, xử lý capitalization date và hồ sơ nghiệm thu. Chi phí không đủ điều kiện phải phân loại riêng trước settlement.
3. **Production order:** đối chiếu issued materials (GI), receipts (GR), confirmations, work center activities và actual costs với order quantity/status. Xác định doanh nghiệp sử dụng **WIP calculation/Results Analysis**, **variance calculation**, **event-based production accounting** hay thiết kế khác.
4. **Maintenance order:** xác định chi phí là bảo trì thường xuyên hay nâng cấp làm tăng lợi ích kinh tế; việc đổi receiver thành asset không tự biến chi phí bảo trì thành chi phí được vốn hóa.
5. **Period control:** receiver active ở kỳ settle; accounting period/CO period mở theo đúng chính sách để post. Không tự mở lại kỳ đã khóa nếu chưa được phép.

### 7.3. Chạy và xác minh settlement

| Bước | Kiểm tra trước hoặc sau chạy |
|---|---|
| **1. Chốt sender** | Xác định tổng chi phí đủ điều kiện settle, các khoản đã settle kỳ trước, WIP/variance và các khoản tạm loại |
| **2. Xác minh receiver/rule** | Receiver category hợp lệ, tỷ lệ hoặc số tiền, valid-from, asset/order/WBS status, company code/controlling area |
| **3. Test run** | Xem lỗi rule, kỳ, G/L mapping, thiếu dữ liệu hoặc số tiền khác dự kiến; test log **chưa phải chứng từ đã ghi** |
| **4. Post thực tế** | Lưu run ID, accounting/CO document, reference sender/receiver và kỳ |
| **5. Reconcile** | Net sender eligible cost, settled amount và residual; receiver ghi tăng đúng bản chất |
| **6. Xử lý sau chạy** | Phân loại sai số/rounding, chứng từ phát sinh muộn, yêu cầu reversal/re-settlement; ghi bằng chứng phê duyệt |

Phép tính đối soát ở mức đơn giản:

\[
\text{Residual eligible}=\text{Eligible cost available for settlement}-\text{Settled amount}
\]

Nếu quy tắc cho **100% settlement**, đã xử lý đầy đủ chứng từ và không có giới hạn khác, residual eligible kỳ tương ứng thường được kỳ vọng **0**. Tuy nhiên dòng số dư xem trong order report có thể bao gồm các loại chi phí/giá trị khác nhau, và phương pháp settlement có thể giữ WIP hoặc chi phí chưa đủ điều kiện. Vì thế cần kiểm tra **đúng loại balance và settlement policy** trước khi kết luận.

### 7.4. Thứ tự riêng cho lệnh sản xuất

Ví dụ một **production order** có chi phí thực tế từ MM GI, nhân công/giờ máy từ PP confirmation, overhead từ CO và receipts thành phẩm. Kỳ cuối tháng cần đánh giá **order đang dở dang hay đã hoàn thành về mặt kế toán**:

- Nếu hàng còn dở dang, doanh nghiệp có thể cần WIP valuation/posting theo phương pháp cấu hình; **không ép toàn bộ actual costs thành variance** chỉ để settle.
- Nếu order đã hoàn tất theo điều kiện liên quan (ví dụ delivered/technically completed tùy thiết kế), có thể cần tính variance, xác định nơi hạch toán chênh lệch và settlement.
- Nếu hệ thống sử dụng **event-based production cost posting** trong S/4HANA, WIP/variance có thể được ghi theo sự kiện, nên không giả định bắt buộc có đủ các batch jobs giống quy trình cổ điển.
- Nếu GR chưa đủ hoặc confirmation thiếu, phải làm rõ dữ liệu thực tế trước khi settlement. Status của order và quy tắc end-of-period có thể thay đổi cách phân loại WIP/variance.

**Ví dụ phân biệt:** order planned 100 EA, đã nhận 70 EA, còn work-in-process 30 EA. Không thể lấy 30 EA thiếu GR nhân giá thành chuẩn rồi tự post “chi phí thiếu” nếu chưa kiểm chứng quantity, order status, method WIP và các bước vật tư/confirmation đã hạch toán. Phải truy lượng và chi phí theo document trước.

## 8. Ví dụ xuyên suốt một kỳ khóa sổ

**Toàn bộ ví dụ là giả định đào tạo**, dùng **tháng 03/2027**, company code **VN01**, controlling area tương ứng, tiền tệ **VND**, một valuation view/ledger và không có postings muộn, reversals, thuế hay chênh tỷ giá. Ba luồng bên dưới **cùng kỳ kế toán** nhưng có nguồn chi phí độc lập được nêu rõ; không đưa chi phí của internal order đầu tư vào tổng phân bổ cost center sản xuất.

### 8.1. Khấu hao tài sản sản xuất

Tài sản **MACHINE-01** nguyên giá **240.000.000 VND**, khấu hao đường thẳng **60 tháng**, không có giá trị còn lại và bắt đầu khấu hao từ **01/01/2027**. Tài sản gán cost center **CC-PROD**. Tháng 01 và 02 đã post mỗi tháng **4.000.000 VND**; cần hoàn tất tháng 03.

| Phép kiểm tra | Giá trị |
|---|---:|
| Khấu hao tháng 03 phải post theo giả định | 240.000.000 / 60 = **4.000.000 VND** |
| Khấu hao lũy kế đến hết tháng 03 | 3 × 4.000.000 = **12.000.000 VND** |
| Giá trị còn lại cuối tháng 03 | 240.000.000 − 12.000.000 = **228.000.000 VND** |
| Chi phí khấu hao tháng 03 tại CC-PROD | **4.000.000 VND** |

Đầu ra cần là **FI posting Dr Depreciation expense CC-PROD / Cr Accumulated depreciation 4.000.000 VND** theo thiết kế G/L. Bản depreciation plan thể hiện 4 triệu nhưng chưa có FI document thì **chưa đạt yêu cầu close**.

### 8.2. Phân bổ chi phí cost center dùng chung

Ngoài khấu hao tháng 03, giả định đã có:

- **CC-PROD:** chi phí vận hành trực tiếp khác **18.000.000 VND**; cộng khấu hao tháng 03 **4.000.000 VND**, tổng trước phân bổ **22.000.000 VND**.
- **CC-MAINT:** chi phí dịch vụ bảo trì dùng chung đã post **12.000.000 VND**, không gồm khấu hao nói trên.
- **CC-ADMIN:** chưa có chi phí nào trong *phạm vi ví dụ* trước phân bổ (số này không có nghĩa doanh nghiệp không phát sinh chi phí quản trị khác).
- Cycle phân bổ **100%** chi phí CC-MAINT: **75%** sang CC-PROD, **25%** sang CC-ADMIN theo tiêu thức đã phê duyệt. Cả hai receiver hợp lệ, không có rounding và không có chi phí bị loại.

Tính lượng phân bổ:

~~~text
Sender CC-MAINT              = 12.000.000 VND
Receiver CC-PROD (75%)       =  9.000.000 VND
Receiver CC-ADMIN (25%)      =  3.000.000 VND
Tổng receiver               = 12.000.000 VND
Sai lệch sender - receivers  =          0 VND
~~~

| Cost center | Net chi phí trước cycle | Biến động cycle | Net chi phí sau cycle |
|---|---:|---:|---:|
| **CC-PROD** | 22.000.000 | +9.000.000 | **31.000.000** |
| **CC-MAINT** | 12.000.000 | −12.000.000 | **0** |
| **CC-ADMIN** | 0 | +3.000.000 | **3.000.000** |
| **Tổng phạm vi** | **34.000.000** | **0** | **34.000.000** |

Chứng từ phân bổ biểu diễn sự chuyển chi phí **trong cùng phạm vi**: sender được credit tổng **12 triệu** và receivers debit **9 triệu + 3 triệu**. Phương pháp distribution có thể giữ chi tiết original cost accounts; assessment có thể dùng secondary cost account phù hợp. **Tổng net chi phí toàn phạm vi không tự tăng lên 46 triệu** chỉ vì có thêm dòng debit receivers.

Lưu ý **CC-PROD = 31 triệu** là số chi phí trên cost center sau allocation, **không mặc nhiên là giá vốn 31 triệu của một lô hàng**. Đưa chi phí này vào giá thành sản xuất/lệnh sản xuất đòi thiết kế activity allocation, overhead hoặc costing/actual costing và lượng hoạt động tương ứng; không tự kết chuyển một cost center balance thẳng sang production order.

### 8.3. Settlement internal order đầu tư đến AuC

Độc lập với cost centers ở mục 8.2, **internal order IO-INV-10** đang tập hợp các khoản **được phê duyệt vốn hóa** để xây dựng thiết bị mới:

| Nguồn chi phí đã ghi vào IO-INV-10 | VND |
|---|---:|
| Vật tư đầu tư | 30.000.000 |
| Dịch vụ lắp đặt đủ điều kiện vốn hóa | 20.000.000 |
| **Tổng chi phí đủ điều kiện settle** | **50.000.000** |

Giả định **settlement rule = 100%** cho receiver **AuC-10**, toàn bộ 50 triệu hợp lệ, không có WIP/chi phí bị loại, chưa settle trước đó và kỳ/receiver đều mở, hợp lệ:

~~~text
Sender eligible cost (IO-INV-10) = 50.000.000 VND
Settled to AuC-10               = 50.000.000 VND
Residual eligible cost          =          0 VND
~~~

Bút toán **mang tính sơ đồ** cho phần vốn hóa là **Dr AuC 50.000.000 VND / Cr tài khoản bù kết chuyển/settlement theo cấu hình 50.000.000 VND**. Trên đối tượng CO, kiểm tra sender được credit chi phí có thể settle và AuC được ghi tăng theo thiết kế. Chi tiết G/L/CO secondary accounts và postings phụ thuộc cấu hình vốn hóa; không suy rằng mỗi hệ thống luôn có đúng một cặp tài khoản như trên.

**AuC chưa phải máy được đưa vào sử dụng.** Chi phí tập hợp trên AuC không mặc nhiên bắt đầu khấu hao của tài sản mới trong tháng 03. Khi nghiệm thu/hoàn tất và chuyển từ AuC sang tài sản cuối cùng, doanh nghiệp kiểm tra capitalization/depreciation start dates theo chính sách để xác định **kỳ bắt đầu khấu hao**.

### 8.4. Tổng hợp kiểm tra ba luồng

| Phạm vi kiểm tra | Phải đạt | Bằng chứng |
|---|---|---|
| MACHINE-01 / FI-AA | Khấu hao tháng 03 **4 triệu** đã post, lũy kế **12 triệu** | Asset values + FI docs + cost center |
| Cycle CC-MAINT | Credit sender **12 triệu**, debit receivers **9 + 3 triệu**, total **0** chênh | Allocation log + CO/FI line items |
| Cost center scope | Net **34 triệu** trước/sau phân bổ | Cost center balances theo kỳ, cùng phạm vi |
| IO-INV-10 | Eligible **50 triệu**, settle **50 triệu**, residual eligible **0** | Settlement document + sender line items |
| AuC-10 | Tăng **50 triệu** từ settlement được chấp thuận | AuC/asset history + FI/CO postings |

**Không cộng dồn 34 triệu chi phí cost centers với 50 triệu của internal order rồi gọi đó là “tổng chi phí đã phân bổ”.** Đây là hai luồng nghiệp vụ khác nhau. Để lập báo cáo tài chính tổng thể, cần xem toàn bộ tài khoản, postings nguồn, kết chuyển vốn hóa, intercompany và các bút toán khác; bảng trên chỉ đối soát từng luồng trong ví dụ.

## 9. Đối soát và điều kiện đóng kỳ kế toán

### 9.1. Ma trận đối soát liên phân hệ

| Nguồn → đích | So sánh | Những khóa phải thống nhất |
|---|---|---|
| **FI-AA → G/L** | Posted depreciation, asset acquisition/disposal, accumulated depreciation, NBV | Company code, ledger, depreciation area, fiscal period, currency |
| **FI-AA → CO** | Depreciation expense được gán cost center/order đúng theo kỳ | Asset, time-dependent assignment, G/L account, cost object |
| **FI/AP/MM → CO** | Chi phí mua hàng/giá trị tiêu hao đã post vào sender trước khi phân bổ | Document references, account assignment, G/L/cost element, posting date |
| **CO cycle sender → receiver** | Amount, tracing factor, account, valid receivers, cycle log | Controlling area, period, currency, account scope, allocation rule |
| **PP/MM → production order** | GI, confirmation, GR, actual costs, WIP/variance | Production order, material, UoM, movement date, G/L/cost element |
| **PM/PS/internal order → receiver** | Eligible costs, settlement postings, residual | Sender object, settlement rule, receiver asset/cost center, period |
| **AuC → FI-AA/GL** | Vốn hóa theo kỳ, chuyển tài sản, depreciation start | Asset number/subnumber, transaction type, capitalization date, ledger |
| **FI/CO → báo cáo khóa sổ** | Trial balance, balance sheet/P&L, cost center/segment/profit center | Accounting principle, ledger, currency và cut-off |

Một số nguồn có cùng giao dịch xuất hiện dưới hai lớp (ví dụ chứng từ FI và dòng CO/Universal Journal); **không cộng hai lớp** như thể là hai chi phí độc lập. Khi tài khoản và số tiền đúng nhưng cost center sai, phải xử lý như **sai đối tượng chịu chi phí**, không khẳng định đã reconciled chỉ vì tổng G/L khớp.

### 9.2. Kiểm tra tổng và roll-forward

Trong phạm vi các giao dịch có đủ chi tiết:

~~~text
Asset closing NBV
  = Opening NBV
  + Capitalized additions - Disposals at NBV
  - Depreciation / impairments
  + Other adjustments, transfers or write-ups (nếu có)

Allocation delta (net, cùng phạm vi)
  = Total receiver debit - Total sender credit
  = 0 (nếu không có chênh lệch hợp lệ do phạm vi)

Settlement eligible residual
  = Eligible sender cost - Settled amount

Financial document balance (mỗi document)
  = Total debit - Total credit
  = 0
~~~

Phương trình asset roll-forward ở trên **mang tính khái quát**: khi chuyển tài sản, đánh giá lại, partial retirement, accounting depreciation areas khác nhau, impairment hoặc các kỳ trước điều chỉnh, phải sử dụng báo cáo asset movement đủ nhóm và đúng ledger/currency. Không coi mọi chênh lệch roll-forward là “khấu hao sai”.

### 9.3. Tiêu chí hoàn thành và quyền khóa

Người có trách nhiệm ký duyệt chỉ nên xác nhận kỳ đã sẵn sàng khóa khi:

1. **Không còn nguồn chứng từ trọng yếu đang treo** theo cut-off và phạm vi đã thống nhất, hoặc ngoại lệ có người chịu trách nhiệm và biện pháp xử lý được duyệt.
2. **Khấu hao đã post** cho các area/ledger/period cần thiết, có đối soát asset–G/L–CO; mọi failed assets được xử lý.
3. **Allocation cycles đã ghi sổ** đúng thứ tự, đầy đủ tracing factors và receiver, amount cân bằng; residual có giải thích.
4. **Settlement/WIP/variance** hoàn tất theo loại đối tượng; receiver và eligible residual khớp quy tắc; không còn job/error log chưa được phân loại.
5. **FI Trial Balance, subledger và CO reports** được đối chiếu trên cùng ledger/period/currency; sai lệch trọng yếu có quyết định.
6. Bộ hồ sơ close có **job IDs, log, FI/CO documents, bảng reconciliation, người chuẩn bị/người duyệt và timestamp**.

Khóa kỳ là kiểm soát **posting authorization và time window**, không tự sửa lỗi hạch toán. Nếu có chứng từ phát sinh muộn, cần quy trình **late adjustment/reopen** được phê duyệt và đánh giá tác động downstream thay vì thay số báo cáo mà không có chứng từ.

## 10. Điều tra ngoại lệ và phục hồi close có kiểm soát

### 10.1. Khi khấu hao chưa xuất hiện hoặc khác giá trị dự kiến

| Hiện tượng | Nguyên nhân cần kiểm tra | Bằng chứng/hành động |
|---|---|---|
| Asset có planned depreciation nhưng FI expense không tăng | Posting run chưa chạy hoặc failed; area/ledger không post vào sổ đang xem | Job log, run parameters, depreciation posting document, ledger |
| Một asset không có khấu hao trong tháng | Capitalization/depreciation start date, depreciation key, useful life, trạng thái asset, giá trị còn khấu hao | Asset master và planned values; kiểm tra giao dịch tăng/giảm |
| Tổng khấu hao FI cao hơn bảng asset | Cộng sai depreciation areas, nhiều ledger, posting điều chỉnh/reversal, kỳ khác | Drill down FI line items theo asset/reference, area/ledger/period |
| Chi phí khấu hao đúng nhưng lệch cost center | Time-dependent assignment, account assignment theo kỳ hoặc thay đổi master | Asset assignment history, FI/CO line item, người duyệt thay đổi |
| Khấu hao âm hoặc điều chỉnh lớn | Backdated asset transaction, transfer/retirement, revaluation, write-up hoặc catch-up | Asset movements và log tính khấu hao theo từng kỳ |
| Tài sản đã hoàn tất nhưng chưa bắt đầu khấu hao | Nghiệm thu/chuyển AuC chưa post, ngày khấu hao chưa thiết lập | AuC/final asset transfer, capitalization và depreciation start |

**Cách làm:** đối chiếu planned vs posted theo **đúng asset/area/period/ledger**, xác định chứng từ thiếu hoặc dữ liệu master sai, kiểm tra khả năng **recalculate/adjust** theo tính năng được hỗ trợ và phê duyệt. Không chạy lại depreciation posting một cách mù quáng; với một số cấu hình, chương trình có cơ chế xử lý delta/run repeat riêng. Cần đọc **run status và tài liệu đã post** trước khi thực hiện lại.

### 10.2. Khi phân bổ cost center sai hoặc không cân

| Hiện tượng | Khả năng nguyên nhân | Cách khoanh vùng |
|---|---|---|
| Cycle hoàn thành nhưng amount = 0 | Sender không có chi phí thuộc nhóm được chọn, sai period hoặc account range | So cost center line items với sender selection |
| Cost center nhận bị bỏ sót | Receiver không hợp lệ, tỷ lệ/segment thiếu, tracing factor bằng 0 hoặc master data không hợp lệ | Cycle segment, receiver validity, statistical key figure |
| Chi phí nhận lớn bất thường | Sender được post trễ, cycle chạy nhầm scope, tỷ lệ hoặc duplicate allocation | So run history, sender balance trước/sau và FI/CO docs |
| Sender còn residual khi kỳ vọng 100% | Chi phí ngoài phạm vi, cap, rounding, phân bổ một phần hoặc cycle failed | Recon sender by G/L, amount categories và log |
| Expense total trên báo cáo tăng gấp đôi | Cộng đồng thời dòng sender gốc và receiver debit mà bỏ qua sender credit; báo cáo gross vs net | Reconcile net postings theo chiều debit/credit |
| Receiver chi phí sai nơi | Cost center thuộc công ty khác, sai tracing factor hoặc business owner | Rà lại cost center hierarchy, rule và dữ liệu thực tế |

Khi phải điều chỉnh allocation đã post, xác nhận có **chức năng reversal đối với cycle/run** hoặc loại correction có reference phù hợp; không chạy thêm một cycle giống hệt để “ghi đè” kết quả cũ. Nếu nguồn chi phí thay đổi sau khi đã phân bổ, cần **quyết định chạy delta hoặc reverse-and-rerun theo quy trình**, đối soát cả ảnh hưởng lên settlement downstream.

### 10.3. Khi settlement có lỗi hoặc sai receiver

| Hiện tượng | Nguyên nhân điển hình | Kiểm soát |
|---|---|---|
| Không thể settle internal order/WBS | Thiếu/không hợp lệ settlement rule, receiver không active, sai valid-from, thiếu authorization | Rule, profile, receiver master, status và log error |
| Settle ra số 0 dù sender có chi phí | Chi phí ngoài eligible scope, thuộc kỳ khác, đã settle hoặc method riêng | Eligible cost, settlement history, cost element/source structure |
| AuC không ghi tăng | Rule không đến AuC đúng, account mapping sai hoặc settlement chưa post | FI-AA/asset document, settlement document, receiver |
| Cùng một order bị settle hai lần theo người dùng nghi ngờ | Rerun khác mode/period, correction postings hoặc duplicate custom job | Document references, run IDs, net amount; xác định có cơ chế chống trùng |
| Production order thiếu variance | Chưa đạt trạng thái/công đoạn thích hợp, dữ liệu GI/GR/confirmation thiếu, variance job lỗi | Costing method, order status, WIP/variance run log |
| Order còn residual sau settle | Rule chỉ settle một phần, có WIP, cost sau run, khoản không đủ điều kiện, rounding | Reconcile eligible/open costs, document timestamps |
| Sender settle sai tài sản nhận | Sai rule/receiver hoặc thay master trước run | Lần theo settlement doc và asset movement; correction theo quyền |

**Không đồng nhất status order với settlement status.** Lệnh có thể TECO nhưng cost/variance chưa xử lý; internal order có thể còn open hợp lệ sau settlement một phần; AuC có thể vẫn đang xây dựng. Người xử lý phải so **giá trị, chứng từ, loại chi phí và chính sách**, không tự gán zero cho tất cả.

### 10.4. Runbook phục hồi khi một bước đóng kỳ bị sai

1. **Chốt phạm vi sự cố:** company code, controlling area, period, ledger, currency, asset/order/cost center, job và document IDs; lưu snapshot trước khi điều chỉnh.
2. **Đánh dấu downstream impact:** nếu khấu hao sai ảnh hưởng sender của allocation, phải xem lại cả allocation; nếu allocation sai đưa chi phí vào order, settlement sau đó cũng bị ảnh hưởng.
3. **Đọc log và tìm nguyên nhân gốc:** master data, configuration, missing posting, failed interface, thời gian/currency, quyền hoặc chênh lệch số lượng từ logistics/sản xuất.
4. **Chọn cách sửa được hệ thống hỗ trợ:** sửa chứng từ nguồn khi được phép, reversal/correction của posting/cycle/settlement hoặc xử lý delta theo nguyên tắc ghi sổ; luôn theo thẩm quyền và quy trình kiểm toán.
5. **Chạy lại đúng thứ tự phụ thuộc** sau khi các nguồn đã ổn định; kiểm tra không phát sinh posting trùng. Không lặp cả chuỗi không có chủ đích.
6. **Đối soát lại** asset–G/L, sender–receiver, eligible–settled–residual, WIP/variance và trial balance; lưu phiên bản reconciliation mới.
7. **Ghi nhận sự cố và phê duyệt đóng:** nguyên nhân, tác động, chứng từ gốc/đảo/thay thế, ai sửa, ai kiểm và chính sách ngăn tái diễn.

Nếu kỳ đã khóa và cần ghi nhận điều chỉnh, xử lý theo chính sách **reopening/late entry hoặc kỳ điều chỉnh**, có phê duyệt FI/CO. Không lách khóa bằng thay posting date thiếu kiểm soát.

## 11. Bộ tình huống kiểm thử chức năng (UAT)

Bộ kiểm thử này giả định một **company code/controlling area và period thử nghiệm**, test asset và cost objects đã có đầy đủ master/config phù hợp. Dữ kiện, rule và expected results của từng case cần được phê duyệt trong test matrix trước khi chạy trên hệ thống.

| ID | Thiết lập dữ liệu test | Hành động kiểm thử | Kết quả cần xác minh |
|---|---|---|---|
| **CLOSE-01** | Asset nguyên giá 240 triệu, straight-line 60 tháng, đủ điều kiện tháng M | Test rồi post depreciation | Planned tháng 4 triệu, FI posting 4 triệu ở đúng ledger/period/cost center |
| **CLOSE-02** | Asset có depreciation start sau kỳ M | Chạy tính/khấu hao kỳ M | Không phát sinh khấu hao sai kỳ; giải thích dựa asset values và start date |
| **CLOSE-03** | Asset gán CC-OLD trước ngày hiệu lực đổi sang CC-NEW | Post khấu hao ở kỳ sau ngày đổi hợp lệ | Account assignment theo effective date/time-dependent rule |
| **CLOSE-04** | CC-MAINT 12 triệu, receivers PROD 75%, ADMIN 25% | Test rồi post cycle | Debits 9 triệu + 3 triệu, sender credit 12 triệu, net toàn phạm vi không đổi |
| **CLOSE-05** | Receiver không hợp lệ hoặc tracing factor thiếu | Test allocation | Có lỗi/cảnh báo theo rule; không phê duyệt kết quả sai số tiền |
| **CLOSE-06** | Cycle đã post, source cost được điều chỉnh tăng theo chứng từ hợp lệ | Thử xử lý delta/correction theo thiết kế | Không có double allocation; chứng từ correction/reference và totals đúng |
| **CLOSE-07** | Internal order đầu tư eligible cost 50 triệu, 100% receiver AuC | Test rồi post settlement | AuC tăng 50 triệu, eligible residual 0, accounting/CO docs cân |
| **CLOSE-08** | Settlement rule thiếu receiver hoặc hết hiệu lực | Test settlement | Có lỗi rõ đối tượng; không tự settle vào receiver khác |
| **CLOSE-09** | Production order còn WIP và chưa hoàn tất | Chạy luồng period-end tương ứng | WIP được xử lý theo method; không mặc nhiên ghi toàn bộ thành variance |
| **CLOSE-10** | Production order hoàn tất, GI/GR/confirm đầy đủ | Chạy variance/settlement theo thiết kế | Actual cost, variance, settlement và status/references khớp |
| **CLOSE-11** | Ledger/currency/phạm vi area khác nhau | Đối chiếu planned/posted depreciation và CO | Không cộng nhầm depreciation areas hoặc currency; reconcile theo cùng scope |
| **CLOSE-12** | Có lỗi posting của một asset trong run | Khắc phục master/config rồi xử lý lại hợp lệ | Không nhân đôi asset đã post; chỉ xử lý phần còn sai/chưa post theo chức năng hỗ trợ |
| **CLOSE-13** | Source cost thay đổi sau khi settlement đã chạy | Tính downstream impact và correction | Allocation/settlement được xử lý lại theo phụ thuộc; residual và FI docs đúng |
| **CLOSE-14** | Tất cả checks đạt nhưng một G/L period đã bị khóa | Thử job có posting trong môi trường UAT | Hệ thống xử lý theo chính sách kỳ, kiểm tra quyền reopen/phê duyệt; không bypass |

Mỗi case phải lưu: **dữ liệu master/chứng từ nguồn, company code, fiscal period, ledger, currency, planned result, test-run log, actual posting document, net sender/receiver balance, trạng thái, người kiểm thử và kết quả PASS/FAIL**. Một test chỉ được coi đạt khi **số tiền, kỳ, người/đối tượng nhận, tài khoản và lịch sử chứng từ** đồng thời hợp lý.

## 12. Bài thực hành tự đối chiếu

Một doanh nghiệp giả định khóa sổ **tháng M**, tất cả số tiền bằng **VND** và cùng một ledger/currency. Tài sản **AS-20** đã bắt đầu khấu hao từ đầu tháng M, nguyên giá **180.000.000**, thời gian khấu hao đường thẳng **60 tháng**, không có giá trị còn lại, không có thay đổi hoặc trích khấu hao đặc biệt trong kỳ; toàn bộ khấu hao tháng M được gán **CC-OPS**.

Trước khi post khấu hao, **CC-OPS** có chi phí trực tiếp khác **11.000.000**. Cost center dùng chung **CC-IT** có tổng chi phí **8.000.000** đã post trong cùng kỳ; giả định không có chi phí khác trong phạm vi bài. Doanh nghiệp phân bổ **100%** chi phí CC-IT: **25%** đến CC-OPS, **75%** đến **CC-ADMIN**, theo tỷ lệ đã xác minh; không có rounding.

Một dòng chi phí **độc lập** thuộc internal order đầu tư **IO-20** là **24.000.000 VND**, toàn bộ đủ điều kiện vốn hóa vào **AuC-20**, settlement rule 100%, không có khoản chưa được phép settle và chưa settle trước đó. Chi phí IO-20 **không nằm trong các cost centers vừa nêu**.

**Yêu cầu:**

1. Tính depreciation của AS-20 trong tháng M và cho biết cần có loại chứng từ gì để xác nhận đã hoàn tất.
2. Tính cost center balances trước và sau khi phân bổ CC-IT, kể cả giá trị tại CC-OPS, CC-IT và CC-ADMIN.
3. Kiểm chứng tổng chi phí trong phạm vi cost centers trước và sau phân bổ; giải thích vì sao không được cộng toàn bộ receivers vào tổng chi phí lần hai.
4. Tính settlement sang AuC-20 và eligible residual của IO-20.
5. Nếu báo cáo **planned depreciation có 3 triệu** nhưng chưa có FI posting, người phụ trách có được ký là “đã khấu hao xong” không? Cần kiểm tra gì?
6. Nếu IO-20 vẫn báo dư eligible **5 triệu** sau khi đã settle 24 triệu, nêu ít nhất ba giả thuyết cần kiểm trước khi tạo adjustment.

<details>
<summary>Đáp án và cách tự đối chiếu</summary>

1. Depreciation tháng M = 180.000.000 / 60 = **3.000.000 VND**. Cần chứng từ **Dr depreciation expense tại CC-OPS / Cr accumulated depreciation** 3 triệu theo sổ và kỳ đúng, cùng job/posting log.
2. Trước allocation (sau khi post khấu hao): CC-OPS = 11 + 3 = **14 triệu**; CC-IT = **8 triệu**; CC-ADMIN = **0**. Allocation: CC-OPS nhận 8 × 25% = **2 triệu**; CC-ADMIN nhận 8 × 75% = **6 triệu**; CC-IT được credit **8 triệu**. Sau allocation: **CC-OPS 16 triệu, CC-IT 0, CC-ADMIN 6 triệu**.
3. Tổng trước = 14 + 8 + 0 = **22 triệu**; sau = 16 + 0 + 6 = **22 triệu**. Receiver debit phải được đối ứng bằng sender credit, nên cộng receiver debit lần hai sẽ đếm trùng chi phí trong phạm vi.
4. IO-20 settle **24.000.000** sang AuC-20; eligible residual = 24 − 24 = **0 VND**, nếu toàn bộ điều kiện đề bài giữ nguyên. Đây là luồng đầu tư riêng, **không được cộng 24 triệu vào tổng phân bổ cost center 22 triệu**.
5. **Không.** Planned depreciation chưa chứng minh đã post. Phải kiểm tra posting job/run log, FI depreciation/accumulated depreciation lines và cost center/ledger/period, rồi xử lý phần còn thiếu theo quy trình.
6. Có thể do **posting chi phí 5 triệu đến sau settlement**, rule chỉ xử lý một phần/receiver hết hiệu lực, báo cáo hiển thị chi phí không thuộc phạm vi eligible, có reversal/period mismatch hoặc đọc nhầm kỳ/currency. Cần đối chiếu **source line items, settlement history, rule và timestamp** trước khi sửa.

</details>

## 13. Checklist hoàn tất khấu hao, phân bổ và settlement

- [ ] Chốt đúng **company code, controlling area, fiscal period, ledger, currency và phạm vi đối tượng**.
- [ ] Asset acquisitions, transfers, retirements và capitalization đã được đối soát trước depreciation posting.
- [ ] FI-AA **planned và posted depreciation** khớp theo area/ledger/kỳ; có FI document và cost object phù hợp.
- [ ] Các cost centers nguồn đã nhận đủ **AP/MM/PP/PM, payroll, depreciation và activity costs** liên quan.
- [ ] Distribution/assessment/activity cycles có **receiver, tracing factor, hiệu lực và test log** được duyệt.
- [ ] Allocations đã post **đúng kỳ**, sender credit = receiver debit trong phạm vi; residual giải trình được.
- [ ] Internal order/WBS có **settlement profile/rule/receiver** hợp lệ; AuC chỉ nhận khoản được vốn hóa.
- [ ] Production orders đã xử lý **WIP, variance và settlement** theo trạng thái, phương pháp và thiết kế thực tế.
- [ ] Đã đối chiếu **sender eligible cost, settled amount và residual**; không ép mọi số dư về zero.
- [ ] FI-AA/CO/GL, MM/PP/PM/PS và receiver tài sản/cost center khớp trên **cùng cut-off**.
- [ ] Không còn job failed, tài khoản sai, posting duplicate hay chứng từ không có reference chưa được phân loại.
- [ ] Có bằng chứng **người chuẩn bị, người kiểm tra, người phê duyệt**, biên bản ngoại lệ và kế hoạch xử lý late posting.
- [ ] Posting period chỉ được khóa/hạn chế sau khi người có thẩm quyền xác nhận điều kiện hoàn tất.

Một kỳ đóng sổ đạt chất lượng khi **khấu hao thực sự được ghi sổ, chi phí được phân bổ tới đúng nơi chịu, các order/WBS được quyết toán đúng chính sách và chứng từ xuyên FI-AA–CO–GL–MM–PP/PS/PM có thể truy vết, cân đối**. Người làm SAP Functional cần dựa trên log, master data, chứng từ và phép đối soát theo kỳ/ledger, tránh đồng nhất một job “thành công” với việc mọi số dư và hạch toán đã đúng.
