# Kiểm tra chứng từ chưa ghi sổ, chưa chuyển kế toán hoặc đang bị khóa

> **Chương:** Đối chiếu và khóa sổ  
> **Phạm vi:** SAP_FUNCTIONAL — kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics trên SAP; đối chiếu dữ liệu chủ, chứng từ nguồn và bút toán giữa các phân hệ để xác định sai lệch trước khi khóa sổ.

## 1. Mục tiêu và bối cảnh nghiệp vụ

Khi kết thúc kỳ kế toán, doanh nghiệp cần bảo đảm các nghiệp vụ thuộc kỳ được ghi nhận đầy đủ, đúng **company code**, **ngày hạch toán**, **tài khoản**, **đối tượng CO**, số lượng và giá trị. Một chứng từ đã tồn tại ở phân hệ nguồn chưa chắc đã có tác động vào sổ cái. Ngược lại, chứng từ có trạng thái “bị khóa” đôi khi **đã được ghi sổ** và chỉ bị ngăn thanh toán, phát hành hoặc xử lý tiếp.

Sau bài này, người học có thể:

1. Phân biệt các trạng thái **draft/held**, **parked**, **posted**, **not transferred to accounting**, **blocked**, **reversed/cancelled** và **chờ phê duyệt**.
2. Xác minh chứng từ nguồn trong MM, SD, PP, logistics và FI/CO đã tạo tài liệu kế toán hay chưa; không suy trạng thái sổ cái từ giao diện nghiệp vụ.
3. Truy nguyên nhân lỗi chuyển kế toán, lỗi dữ liệu chủ, sai kỳ hạch toán hoặc khóa xử lý theo workflow.
4. Đối chiếu các ngoại lệ theo **cut-off**, lượng, giá trị, đối tượng chịu trách nhiệm và tác động đến báo cáo kỳ.
5. Lập danh sách ngoại lệ có bằng chứng, đề xuất cách khắc phục theo quyền và đánh dấu đã kiểm chứng sau khi sửa.

Đây là một phần quan trọng của quy trình **financial close and reconciliation**. Không nên coi mọi tài liệu chưa ghi sổ là sai: một số nghiệp vụ chỉ được post sau khi đáp ứng điều kiện hoặc ở kỳ khác theo chính sách đã phê duyệt. Mục tiêu kiểm chứng là xác định **trạng thái thực**, **trạng thái đáng lẽ phải có tại thời điểm khóa sổ** và **khoảng chênh lệch cần xử lý**.

Các màn hình và giao dịch tham chiếu trong bài mang tính định hướng cho SAP ECC hoặc SAP S/4HANA; chức năng thực tế phụ thuộc phiên bản, Fiori hoặc SAP GUI, quyền truy cập và cấu hình. Ví dụ số liệu là tình huống học tập giả định, không phải trích xuất từ hệ thống của doanh nghiệp.

## 2. Từ trạng thái giao dịch đến trạng thái ghi sổ

### 2.1. Các trạng thái không được đánh đồng

| Trạng thái/khái niệm | Ý nghĩa nghiệp vụ | Đã ảnh hưởng G/L hay chưa? | Cần xác minh |
|---|---|---|---|
| **Draft / Held** | Người dùng lưu tạm, có thể chưa hoàn tất dữ liệu hoặc chưa tạo tài liệu có giá trị hạch toán | **Thường chưa**, phụ thuộc ứng dụng | Đã tạo loại tài liệu nào, ai đang giữ, có bước submit/post hay không |
| **Parked FI document** | Chứng từ FI đã được lưu để kiểm tra, phê duyệt hoặc hoàn thiện trước khi post | **Chưa phải posted FI journal** | Tình trạng parked, người duyệt, số tài liệu parked, kỳ dự kiến và bước post còn thiếu |
| **Posted accounting document** | Đã hạch toán hợp lệ vào sổ theo ngày/kỳ, có tài liệu kế toán tương ứng | **Có** theo nguyên tắc ghi nhận đang dùng | Company code, fiscal year, posting date, tài khoản, số tiền, reversal/clearing |
| **SD billing not transferred to accounting** | Chứng từ billing đã tồn tại nhưng chưa tạo hoặc chưa chuyển thành tài liệu FI phù hợp | **Chưa có accounting posting tương ứng với billing đó** | Accounting status, error log, billing block, account determination, posting period |
| **Invoice blocked for payment** | Hóa đơn nhà cung cấp đã post nhưng bị chặn thanh toán do kiểm tra giá, lượng, chất lượng hoặc chính sách | **Có thể đã ghi FI/AP và GR/IR** | Có accounting document chưa, payment block có ảnh hưởng gì, ai được release |
| **Billing block trước khi lập hóa đơn** | Đơn hoặc delivery bị chặn lập billing theo quy tắc | **Chưa có invoice FI từ bước billing chưa diễn ra** | Block nằm ở đâu, tác động đến billing due list và kỳ doanh thu |
| **Posting block / kỳ hạch toán đóng** | Không cho hạch toán do kỳ tài chính/vật tư chưa mở hoặc kiểm soát hệ thống | **Giao dịch cần post có thể chưa thành công** | Kỳ kế toán, quyền post, ngày hạch toán, log lỗi |
| **Reversed / Cancelled** | Chứng từ đã bị đảo hoặc hủy qua chuỗi chứng từ được hỗ trợ | **Cần xem cả bút toán gốc và bút toán đảo** | Số chứng từ liên quan, ngày/kỳ đảo, lượng và giá trị thuần |
| **Workflow pending / rejected** | Chờ phê duyệt hoặc đã bị từ chối | **Phụ thuộc vị trí workflow** | Chưa post, đã post hay chỉ chặn bước tiếp theo? |

**Ba câu hỏi bắt buộc cho mỗi ngoại lệ:**

1. Chứng từ đang xem là **đơn hàng, chứng từ vận hành, chứng từ billing, chứng từ parked hay accounting document**?
2. Đã có **chứng từ kế toán đã post** liên kết với giao dịch này chưa? Nếu có, nằm ở company code, kỳ và tài khoản nào; có bị đảo không?
3. Nếu chưa có, đó là **hành vi đúng theo quy trình** hay là **một bước bị thiếu/lỗi trước khi khóa sổ**?

Ví dụ, purchase order mới được duyệt thông thường chưa tự ghi nhận hàng tồn hay công nợ; nhưng goods receipt của vật tư định giá có thể đã ghi tăng tồn và ghi nhận GR/IR. Đơn vị kiểm chứng phải biết mốc ghi nhận mà cấu hình và chính sách kế toán của doanh nghiệp quy định.

### 2.2. “Chưa chuyển kế toán” có thể chỉ là trạng thái ở một phân hệ

Với **SD billing**, công ty có thể đã tạo hóa đơn nhưng accounting transfer thất bại hoặc chưa được thực hiện. Kế toán phải xem **trạng thái chuyển FI và log lỗi** trên chính billing document; không kết luận đã ghi doanh thu chỉ từ số hóa đơn.

Với **MM logistics invoice**, cần phân biệt hóa đơn mới được lưu/parked, hóa đơn đã post và hóa đơn đã post nhưng bị payment block. Một hóa đơn ở trạng thái blocked for payment có thể đã ghi AP và GR/IR; việc gỡ payment block không đồng nghĩa tạo lại accounting document.

Với **goods movement**, cần phân biệt chứng từ được nhập vào màn hình, goods movement **đã post**, và material document có hay không có accounting document tương ứng. Có giao dịch vật tư không phát sinh bút toán tài chính ở bước đó do loại tồn, tính định giá hoặc thiết kế luồng. **Không có FI document** không mặc nhiên là lỗi nếu nghiệp vụ và cấu hình không yêu cầu FI posting.

## 3. Khung dữ liệu kiểm chứng cho một kỳ khóa sổ

Trước khi mở danh sách lỗi, thống nhất bối cảnh sau:

| Chiều kiểm chứng | Cần chốt trước khi phân tích | Sai lệch nếu bỏ qua |
|---|---|---|
| **Pháp nhân/kỳ** | Company code, ledger nếu áp dụng, fiscal year, posting period, kỳ đặc biệt nếu dùng | Lấy chứng từ của công ty/kỳ khác làm khoản còn treo |
| **Cut-off** | Ngày khóa nghiệp vụ, thời điểm trích báo cáo, posting date và document date | Giao dịch có chứng từ ngày cuối kỳ nhưng đã post sang kỳ sau |
| **Nguồn dữ liệu** | Loại chứng từ và phân hệ: MM, SD, FI, PP, logistics, interface | Trộn đơn mua mở với hóa đơn chưa post |
| **Trạng thái** | Draft, parked, posted, payment/billing block, transferred, reversed | Đếm cả chứng từ đã post hoặc đã đảo là “chưa ghi sổ” |
| **Đơn vị** | Đồng tiền chứng từ, local currency, group currency, UoM, tỷ giá | Cộng giá trị nhiều loại tiền hoặc cộng trùng quantity |
| **Khóa tham chiếu** | Document number, company code, fiscal year, item, reference, PO/SO/delivery | Đối chiếu nhầm tài liệu có số giống nhau |
| **Phê duyệt** | Người có quyền post/release, workflow, lý do giữ | Giải phóng chứng từ sai thẩm quyền hoặc sai chính sách |

Đối với SAP S/4HANA, cần đọc trạng thái chứng từ và bút toán trên sổ cái/Universal Journal theo công cụ được triển khai. Không dùng riêng một bảng hoặc một báo cáo tổng hợp để suy rằng mọi transaction đều đã hoàn tất; cần truy **reference giữa chứng từ nguồn và accounting document** và lưu ảnh chụp/log ở cùng thời điểm cut-off.

**Quy ước danh sách ngoại lệ:** mỗi dòng biểu diễn một **document/item có vấn đề cụ thể**; một chứng từ có nhiều item có thể ảnh hưởng các tài khoản khác nhau. Khi tính tổng tác động, quy đổi đúng loại tiền và loại trừ chứng từ đảo, trùng tham chiếu hoặc chưa thuộc phạm vi. Giá trị nghiệp vụ chưa xử lý không phải lúc nào cũng bằng chênh lệch sổ cái.

## 4. Điểm kiểm tra theo phân hệ

### 4.1. FI — tài liệu tạm giữ, parked, lỗi post và chứng từ đảo

Tình huống cần xem:

- Người dùng đã **save as draft/hold** hoặc **park** nhưng chưa post trước hạn khóa sổ.
- Chứng từ có đủ chứng từ nguồn nhưng **chưa được workflow phê duyệt**; workflow bị từ chối hoặc người phụ trách chưa xử lý.
- Chứng từ post lỗi do **posting period đóng**, tài khoản không cho ghi sổ, thiếu cost center/profit center, sai thuế/đồng tiền hoặc không cân Nợ/Có.
- Chứng từ đã post nhưng bị **reversed**; không thể tính số gốc như khoản hiện còn trên G/L nếu đã có bút toán đảo hợp lệ.
- Tài liệu có thể đang chờ chuyển qua giao diện hoặc job; cần biết lần chạy cuối và trạng thái **thành công/thất bại** thay vì mặc định “chưa thấy nên chưa post”.

Trong SAP GUI truyền thống, có thể gặp nghiệp vụ hiển thị/ghi sổ parked document như **FBV3/FBV0**; tài liệu đã post thường tra ở **FB03**, còn Fiori có các ứng dụng tương đương tùy quyền. Khi xác minh, lưu chứng từ parked và đối chiếu chứng từ posted thực tế nếu phát sinh, không ghi hai lần.

### 4.2. MM — mua hàng, nhận hàng và hóa đơn nhà cung cấp

Luồng tham khảo cho vật tư có định giá:

~~~mermaid
flowchart LR
    A[Purchase order] --> B[Goods receipt được post]
    B --> C[Material và accounting document nếu nghiệp vụ có định giá]
    C --> D[GR/IR đang mở]
    D --> E[Logistics invoice được post]
    E --> F[AP và GR/IR được cập nhật]
    E --> G{Payment block?}
    G -- Có --> H[Chờ xử lý chênh lệch và quyền release]
    G -- Không --> I[Tiếp tục quy trình thanh toán]
~~~

Kiểm tra theo trình tự:

1. Đơn mua tồn tại nhưng **chưa nhận hàng**: chưa đủ cơ sở để tự ghi tồn hoặc phải trả theo luồng thông thường; xác minh chính sách accrual/commitment nếu có.
2. **GR đã post**, nhưng invoice **chưa post**: xem GR/IR/open receipt, amount và posting date; chưa tự ghi một công nợ nhà cung cấp chỉ vì có PO.
3. Invoice đã nhập và **parked**: còn bước hoàn thiện/phê duyệt và post; kiểm loại tiền, thuế, giá và lượng.
4. Invoice **đã post nhưng payment blocked**: đối chiếu accounting document và số dư AP/GR/IR; không xếp nhầm vào chứng từ chưa ghi sổ.
5. Invoice post lỗi: kiểm mismatch PO–GR–invoice, tolerance, tax, tài khoản, company code, kỳ và thông báo lỗi cụ thể.

Một số điểm tra cứu SAP GUI phổ biến: **ME23N** cho PO history, **MIGO** để xem goods movement, **MIR4** để hiển thị logistics invoice và **MRBR** cho nghiệp vụ xử lý invoice bị khóa thanh toán. Các mã này là gợi ý giao diện, không thay cho quy trình được phê duyệt; không dùng MRBR chỉ để “xóa cảnh báo” khi sai lệch vẫn tồn tại.

### 4.3. SD — billing chưa chuyển FI

Trong luồng bán hàng cơ bản, **sales order → delivery → post goods issue (PGI) → billing → accounting**; việc ghi nhận doanh thu có thể chịu thêm quy tắc kế toán, revenue accounting hoặc nghiệp vụ đặc thù. Vì vậy, cần xác nhận **bước nào đã post và bước nào chưa**.

Các trạng thái thường cần phân loại:

| Trạng thái | Điều đã xảy ra | Điều chưa được suy ra |
|---|---|---|
| Sales order có **billing block** | Đã có đơn bán nhưng còn điều kiện chặn tạo billing | Chưa được suy là hóa đơn hoặc doanh thu đã post |
| Delivery đã PGI | Hàng đã được xuất; có thể đã phát sinh giá vốn/tồn kho theo cấu hình | Không đồng nghĩa invoice và khoản phải thu đã post |
| Billing document có trạng thái chưa chuyển accounting | Hóa đơn nghiệp vụ đã được tạo | Chưa chứng minh đã ghi AR/doanh thu/thuế lên FI |
| Billing đã chuyển FI | Có liên kết accounting document | Vẫn cần kiểm kỳ, tài khoản, giá trị, cancellation và clearing |
| Billing bị hủy | Có quy trình cancellation | Phải tìm chứng từ đảo và tác động FI, không cộng cả gốc và hủy |

Có thể xem billing qua **VF03** và kiểm document flow/status; trên một số hệ thống SAP GUI có công cụ xử lý billing documents chưa chuyển accounting như **VFX3**, kết hợp log lỗi/các ứng dụng Fiori tương đương. Những chương trình này không tự giải quyết vấn đề tài khoản, thuế hoặc kỳ; trước khi release, phải sửa căn nguyên theo quyền.

### 4.4. PP, logistics, CO và luồng tự động

- **PP:** xác minh goods issue nguyên vật liệu, goods receipt thành phẩm, confirmation, backflush và settlement theo đúng thời điểm. Một lệnh sản xuất chưa settled có thể khiến chi phí/WIP/variance chưa được kết chuyển, dù các movement tồn kho đã post.
- **Logistics/Warehouse:** kiểm tra việc hoàn thành delivery, PGI/GR, hàng trên đường, batch và số lượng thực post. Chỉ chứng từ delivery được tạo nhưng chưa PGI thường chưa tương đương xuất kho thực tế.
- **CO:** xem đối tượng chi phí, cost center, internal order, allocation và kỳ chạy settlement. Không đồng nhất chi phí chưa phân bổ với FI document chưa post.
- **Interface/job:** nếu chứng từ đi qua IDoc, middleware, API, SAP AIF hoặc batch job, cần đối chiếu **business key, trạng thái xử lý, error log, lần chạy lại và số tài liệu đích**. Một message báo thành công về mặt kỹ thuật có thể chưa đủ chứng minh mọi bút toán nghiệp vụ đã hoàn chỉnh.

Với dữ liệu giữa hai company code, cần kiểm mỗi bên riêng: một bên đã post không chứng minh bên còn lại đã hạch toán; sự khác nhau giữa kỳ giao và kỳ nhận có thể tạo chênh lệch cut-off hợp lệ nhưng phải được giải thích.

## 5. Quy trình rà soát ngoại lệ trước khóa sổ

### Bước 1 — Chốt phạm vi và thời điểm đối chiếu

Ghi **company code**, **kỳ kế toán**, thời điểm xuất báo cáo và hệ thống nguồn. Xác định chứng từ có posting date thuộc kỳ đang khóa, nghiệp vụ phát sinh trước cut-off nhưng dự kiến post sau, và giao dịch cố ý thuộc kỳ tiếp theo. Không tự đổi posting date chỉ để đưa số liệu vào kỳ mong muốn.

### Bước 2 — Trích danh sách theo nguồn và trạng thái

Tách ít nhất bốn nhóm:

1. **FI draft/held/parked** hoặc journal chưa post.
2. **SD billing** đã tạo nhưng chưa chuyển accounting, và các **billing block** ngăn tạo hóa đơn phải lập.
3. **MM logistics invoices** parked/posting error hoặc **posted nhưng payment blocked**.
4. **Giao dịch vận hành và CO/interface** chưa hoàn thành bước hạch toán bắt buộc theo thiết kế.

Không gộp các nhóm thành một “số tiền chưa ghi nhận” trước khi xác định tác động kế toán của từng dòng.

### Bước 3 — Đi theo khóa chứng từ thực tế

Từ document/item nguồn, tìm **accounting document + company code + fiscal year**, hoặc status/log giải thích vì sao chưa có. Đối chiếu số tiền, thuế, tiền tệ, ngày hạch toán, account assignment và reversal. Với các chứng từ đã post, cần xác minh chúng không bị lọc ra chỉ vì đang ở ledger, phân hệ hoặc kỳ khác.

### Bước 4 — Xếp loại nguyên nhân

Các nhóm nguyên nhân hay gặp gồm: chưa đến thời điểm post; chờ phê duyệt; thiếu dữ liệu chủ; tài khoản/tax code/CO assignment sai; kỳ đóng; giao diện lỗi; chênh lệch số lượng/giá; billing block; payment block; đảo/hủy chưa hoàn tất; hoặc logic nghiệp vụ không yêu cầu accounting posting ở bước đang xem.

### Bước 5 — Đánh giá tác động lên khóa sổ

Xem riêng:

- **Balance sheet:** tồn kho, GR/IR, phải thu, phải trả, khoản dở dang và accrual.
- **Profit and loss:** doanh thu, giá vốn, chi phí mua hàng, chi phí sản xuất, chênh lệch giá, allocation/settlement.
- **Cut-off:** khoản phát sinh cuối kỳ đang chờ post, hoặc chứng từ post ở kỳ sau cần xử lý theo chính sách.
- **Tuân thủ:** thuế, hóa đơn, approval, segregation of duties và audit trail.

Không định nghĩa độ trọng yếu chỉ bằng số dòng lỗi: một dòng doanh thu lớn có thể nghiêm trọng hơn hàng trăm dòng PO chưa nhận hàng.

### Bước 6 — Chọn xử lý đúng bản chất

Các lựa chọn gồm hoàn thiện hoặc post parked document; sửa dữ liệu chủ/cấu hình rồi chạy lại transfer; thực hiện bổ sung GR, invoice receipt, billing hoặc settlement đúng nghiệp vụ; reverse và tạo lại theo quy trình; ghi nhận accrual/adjusting entry được duyệt; hoặc chấp nhận khoản đang mở có lý do theo chính sách cut-off. Chỉ người có quyền mới thực hiện bước posting/release.

### Bước 7 — Đọc lại kết quả và kết thúc ngoại lệ

Sau xử lý, kiểm tra lại **document flow, FI document, số dư/tác động, thời gian, trạng thái và dấu vết người xử lý**. Ngoại lệ chỉ đóng khi có bằng chứng; không kết luận từ lời báo “đã sửa” hoặc khi màn hình ứng dụng vừa hết thông báo đỏ.

~~~mermaid
flowchart TD
    A[Chốt company code, kỳ và cut-off] --> B[Thu chứng từ theo nhóm nguồn]
    B --> C{Đã có FI posting hợp lệ?}
    C -- Có --> D[Kiểm kỳ, tài khoản, reversal và block còn lại]
    C -- Chưa --> E{Nghiệp vụ có yêu cầu post tại cut-off?}
    E -- Không --> F[Ghi lý do và kỳ dự kiến, theo dõi]
    E -- Có --> G[Kiểm log, workflow, dữ liệu và kỳ]
    G --> H[Sửa căn nguyên theo quyền]
    H --> I[Post hoặc chuyển accounting đúng quy trình]
    I --> J[Đối chiếu lại chứng từ và sổ]
    D --> J
    F --> K[Đưa vào danh sách theo dõi kỳ sau]
    J --> L{Đúng sổ và trạng thái?}
    L -- Không --> G
    L -- Có --> M[Đóng ngoại lệ, lưu bằng chứng]
~~~

## 6. Ví dụ xuyên suốt: ngày chốt 30/11/2026

**Giả định:** công ty **C100**, đơn vị tiền **VND**, kỳ **11/2026**, báo cáo kiểm tra sau khi kết thúc ngày 30/11/2026. Không có thuế, chiết khấu, tiền tệ khác hoặc đảo chứng từ trong ba tình huống độc lập dưới đây. Chúng minh họa **ba loại ngoại lệ khác nhau**, không phải ba bước của cùng một chứng từ.

### Tình huống A — GR đã ghi sổ, logistics invoice còn parked

- PO mua **100 chiếc nguyên vật liệu RM-100**, giá **80.000 VND/chiếc**.
- Hàng về đủ **100 chiếc**, GR đã post trong kỳ 11/2026.
- Giả sử đây là **valuated goods receipt** của vật tư tồn kho định giá, giá nhận và invoice dự kiến trùng giá PO.
- Người mua đã nhập logistics invoice **8.000.000 VND** nhưng **parked**, chưa post.

Sổ đối chiếu minh họa:

| Nghiệp vụ | Số tiền | Tác động theo giả định |
|---|---:|---|
| GR định giá 100 × 80.000 | **8.000.000 VND** | Hàng tồn **Nợ 8.000.000** và GR/IR **Có 8.000.000** đã post |
| Logistics invoice parked | **8.000.000 VND** | **Chưa có AP/IR accounting posting** từ hóa đơn parked |
| GR/IR đang mở do thiếu invoice post | **8.000.000 VND** | Là khoản cần đối chiếu, không phải “mất” toàn bộ giá trị tồn kho |

**Bài kiểm:** kiểm PO history, material document của GR, FI posting của GR, số invoice parked và trạng thái workflow. Khi hóa đơn được duyệt và post hợp lệ, trong ví dụ đơn giản, bút toán invoice có thể làm **Nợ GR/IR 8.000.000, Có AP nhà cung cấp 8.000.000** (bỏ qua thuế và các khoản khác). Khi đó GR/IR của giao dịch này cân đối theo giả định, AP trở thành khoản phải trả. Việc invoice post trong kỳ nào phải theo cut-off và quyền mở kỳ, không được tự gán ngày tùy ý.

**Kết luận tại cut-off:** chứng từ GR đã ghi sổ; invoice đang parked và công nợ nhà cung cấp từ invoice đó **chưa ghi sổ**. Phải phân loại đúng hai trạng thái, không gọi cả PO/GR là “chưa hạch toán”.

### Tình huống B — SD billing tồn tại nhưng chưa chuyển kế toán

- Công ty C100 đã **PGI 60 chiếc thành phẩm FG-200** trong kỳ 11/2026.
- Giả sử giá vốn chuẩn **90.000 VND/chiếc**; PGI đã ghi giảm tồn và ghi giá vốn theo luồng đang dùng.
- SD billing document cho khách đã được tạo với giá bán **150.000 VND/chiếc** nhưng trạng thái **chưa chuyển FI**, do lỗi account determination được phát hiện trên error log.
- Bỏ qua thuế và giả định đây là luồng ghi doanh thu thông thường khi billing post thành công, không có doanh thu hoãn lại.

| Khoản | Công thức | Trạng thái tại cut-off |
|---|---|---|
| Giá vốn xuất hàng | 60 × 90.000 = **5.400.000 VND** | **Đã post** theo giả định |
| Billing cho khách | 60 × 150.000 = **9.000.000 VND** | Có billing nghiệp vụ, **chưa có FI posting tương ứng** |
| Khoản phải thu/doanh thu kỳ vọng từ billing | **9.000.000 VND** trước thuế | Chưa xác nhận ghi FI; kiểm accounting transfer trước khi đưa vào doanh thu đã hạch toán |

**Bài kiểm:** tìm sales order → outbound delivery → PGI → billing → accounting status. Kiểm log chuyển accounting, pricing, customer/partner, tax code, revenue account determination, profit center và posting period. Nếu account determination thiếu, sửa theo quy trình của đội cấu hình, sau đó chuyển lại accounting đúng quyền, xác minh tài liệu FI mới có **company code C100**, posting date/kỳ đúng và giá trị phù hợp. **Không tạo billing thứ hai chỉ vì hóa đơn đầu tiên chưa chuyển FI**.

**Kết luận tại cut-off:** giá vốn và doanh thu có thể lệch kỳ hoặc lệch tiến độ ghi nhận; cần xử lý theo chính sách doanh thu và khóa sổ. Không tự tạo doanh thu thủ công rồi đồng thời post lại billing mà thiếu kiểm soát đối chiếu, vì có nguy cơ ghi nhận trùng.

### Tình huống C — Hóa đơn đã post nhưng bị chặn thanh toán

- Logistics invoice của một nhà cung cấp khác trị giá **4.500.000 VND** đã **post FI/AP** trong kỳ.
- Hóa đơn bị **payment block** do chênh lệch điều kiện/đang chờ xác minh.

Trong trường hợp này, **4.500.000 VND đã có thể nằm trong số dư AP**; phần chưa hoàn tất là điều kiện thanh toán. Đội kiểm chứng phải xem invoice accounting document, payment block reason, số dư công nợ, lịch thanh toán và chủ sở hữu release. Không ghi vào nhóm “chưa chuyển kế toán 4.500.000 VND” hay tạo một AP mới. Cũng không được gỡ block trước khi nguyên nhân giá/lượng/chất lượng được xử lý.

### Tổng hợp đúng bản chất

| Mã ngoại lệ | Tài liệu nguồn | Đã có FI posting nào? | Vấn đề thực sự | Hành động kiểm chứng |
|---|---|---|---|---|
| **A** | GR + logistics invoice parked | **Có FI ở GR**, invoice chưa post | GR/IR còn mở **8.000.000 VND** trong ví dụ | Workflow invoice, kiểm kỳ và invoice posting |
| **B** | SD billing của 60 chiếc | **Có FI ở PGI**, billing chưa transfer | AR/doanh thu billing **9.000.000 VND** chưa được xác nhận trên FI | Log chuyển FI, account determination, post lại theo quyền |
| **C** | MM invoice posted, payment blocked | **Có FI/AP** của hóa đơn **4.500.000 VND** | Chặn thanh toán, **không phải** chặn ghi sổ | Xác minh nguyên nhân payment block và xử lý theo quyền |

**Không cộng 8.000.000 + 9.000.000 + 4.500.000 thành một chỉ tiêu “chưa ghi sổ”.** Từng khoản có đối tượng, phân hệ, trạng thái và tác động khác nhau. Một khoản GR/IR đang mở không đồng nghĩa chênh lệch tài sản ròng; doanh thu chờ chuyển FI không đồng nghĩa tổng số nợ phải thu sai bằng đúng số billing nếu còn điều kiện đặc thù; hóa đơn payment blocked có thể đã post đầy đủ.

## 7. Kiểm tra nguyên nhân và sửa đúng điểm phát sinh

| Triệu chứng | Bằng chứng nên lấy | Hướng xử lý có kiểm soát |
|---|---|---|
| FI journal đang parked lâu | Document type, creator, workflow, approver, trạng thái parked, số tiền | Hoàn thiện field/approval, post theo quyền; kiểm tra FI document sau post |
| SD billing chưa chuyển FI | Billing number, accounting status/error log, account/pricing/tax/period | Sửa căn nguyên, transfer theo quy trình, kiểm FI link; tránh tạo invoice trùng |
| MM invoice chưa post do sai giá/lượng | PO history, GR, invoice item, tolerance message | Đối chiếu lượng nhận thực và điều kiện giá, giải quyết claim/credit hoặc sửa chứng từ đúng quyền |
| MM invoice đã post nhưng payment blocked | Invoice FI/AP, block reason, validation và tolerance | Xử lý nguyên nhân và release payment block khi đủ điều kiện; không post AP lần nữa |
| Kỳ FI không cho post | Company code, posting date, kỳ FI, message và quyền | Phối hợp người quản trị khóa sổ để chọn cách xử lý ngày/kỳ hợp lệ; không tự ý mở lại kỳ |
| Chi phí thiếu cost center hoặc profit center | G/L, account assignment, cost object validity, error log | Bổ sung/correct master data hoặc accounting assignment có phê duyệt |
| Chứng từ vận hành không có accounting document | Material/delivery, movement/status, stock/valuation, process design | Xác định liệu nghiệp vụ có thực sự cần FI posting; nếu cần, xử lý lỗi vận hành/tích hợp |
| Interface/job thất bại | Business reference, message/job ID, timestamp, status, retry history | Sửa payload/mapping/cấu hình, chạy lại an toàn, kiểm tra trùng trước khi retry |
| Chứng từ có reversal trong kỳ sau | Document gốc, reversal number, posting dates, accounting impact | Đối chiếu cả hai kỳ theo chính sách và audit trail; không xóa dấu vết |
| Production order chưa settled | Order, WIP/variance, settlement profile, kỳ CO/FI | Rà kết quả sản xuất, tính WIP/variance và chạy settlement theo lịch khóa sổ |

**Một số công cụ SAP GUI thường gặp:** **FB03** xem posted FI documents, **FBV3/FBV0** với parked documents, **MIR4** xem logistics invoice, **MRBR** xử lý invoice blocked theo luồng được cấp quyền, **VF03** xem billing, **VFX3** trên hệ thống còn hỗ trợ kiểm billing chưa chuyển FI, **ME23N** xem PO history và **MIGO** xem material movements. Báo cáo G/L, customer/vendor line item, journal entries, task list khóa sổ, ứng dụng Fiori và màn hình workflow tùy phiên bản/thiết kế. Cần lưu **đường liên kết chứng từ và trạng thái thực tế** thay vì chỉ ghi tên transaction code.

## 8. Kiểm soát khi xử lý ngoại lệ

### 8.1. Trước khi post hoặc giải phóng

- Xác định **người sở hữu nghiệp vụ** (AP, AR, Sales Operations, Purchasing, Production, Warehouse, FI/CO hoặc IT integration) và người phê duyệt; không để một người tự tạo, tự duyệt và tự xác nhận khoản trọng yếu nếu quy trình phân quyền yêu cầu tách nhiệm vụ.
- Kiểm **posting date/cut-off** và lý do điều chỉnh; không đổi ngày chứng từ gốc để che thời điểm nghiệp vụ.
- Kiểm **trùng chứng từ** theo reference, company code, fiscal year, đối tác, số tiền, quantity và trạng thái reversal trước khi tạo hoặc chuyển accounting lần nữa.
- Nếu cần post thủ công một accrual hoặc điều chỉnh cuối kỳ, ghi rõ **chứng từ nguồn, giả định, tài khoản, kỳ, phê duyệt và cơ chế reverse/đối chiếu với chứng từ vận hành sau này**; tránh ghi trùng khi document nguồn được post.
- Với payment block, phải kiểm sự khác nhau giữa **release for payment** và **post to FI**: hai thao tác giải quyết hai mục tiêu khác nhau.

### 8.2. Sau khi khắc phục

| Kiểm tra sau sửa | Tiêu chí đạt |
|---|---|
| **Trạng thái nguồn** | Không còn lỗi chưa xử lý đối với chính document/item; workflow hoặc reason đã được giải quyết |
| **Kế toán** | Có accounting document đúng company code, fiscal year, posting date, account, amount, tax/CO khi cần |
| **Không trùng** | Chứng từ cũ, mới, đảo/hủy và các bản chạy lại được đối chiếu; tổng ghi nhận net đúng |
| **Đối chiếu phân hệ** | PO/GR/invoice, delivery/billing, production settlement hoặc interface khớp theo nghiệp vụ |
| **Báo cáo khóa sổ** | Kiểm lại G/L, AP/AR, GR/IR, tồn kho hoặc báo cáo ngoại lệ với cùng mốc cut-off |
| **Audit trail** | Có người xử lý, thời điểm, chứng từ tham chiếu, approval và bằng chứng readback |

Nếu chứng từ được post sau ngày chốt báo cáo, báo cáo trước đó có thể vẫn liệt kê ngoại lệ. Cần ghi **thời điểm truy vấn và thời điểm post sau xử lý** để giải thích thay đổi giữa hai lần đối chiếu.

## 9. Ma trận kiểm thử cho SAP Functional

| Test | Dữ liệu/điều kiện | Kết quả mong đợi |
|---|---|---|
| **T01 — FI parked** | FI document parked, chưa post | Được liệt kê đúng nhóm; không coi là G/L posted; xác minh workflow và người duyệt |
| **T02 — FI posted** | Chứng từ FI đã post ở đúng kỳ | Có FI document và line item; không lặp trong danh sách chưa ghi sổ |
| **T03 — Invoice payment block** | MM invoice đã post nhưng bị chặn thanh toán | AP/GR/IR được đối chiếu; ngoại lệ thuộc payment block, không phải accounting transfer |
| **T04 — Invoice parked** | MM invoice parked, GR đã post | Xác định GR/IR còn mở và invoice chưa post; không ghi nhận AP trùng |
| **T05 — SD billing FI error** | Billing đã tạo, accounting chưa chuyển do thiếu account | Kiểm log lỗi, sửa căn nguyên, transfer hợp lệ và xác minh FI mới |
| **T06 — Billing block** | Đơn bán/delivery bị chặn billing | Không tự nhận là billing đã post; kiểm điều kiện chặn và ảnh hưởng kỳ |
| **T07 — Cut-off khác kỳ** | PGI kỳ 11, billing kỳ 12 | Nêu rõ kỳ, chính sách ghi nhận và giá trị chênh; không cộng lẫn báo cáo hai kỳ |
| **T08 — Reversal** | FI document post rồi reverse | Đối chiếu cặp chứng từ, ngày, số tiền net; không tính gốc như khoản còn post nguyên vẹn |
| **T09 — Interface retry** | Message lỗi được xử lý lại | Không tạo chứng từ trùng, có log thành công và document đích |
| **T10 — CO settlement** | Order sản xuất chưa settled | Phát hiện WIP/variance/CO chưa hoàn tất theo lịch, không gán nhầm là SD billing lỗi |
| **T11 — Không yêu cầu FI posting** | Transfer vật tư/đối tượng không định giá tại bước đang xem | Xác nhận đúng cấu hình; loại khỏi ngoại lệ “thiếu FI” nếu không yêu cầu accounting |
| **T12 — Tài khoản/kỳ sai** | Accounting document đã post nhưng sai fiscal period hoặc G/L | Nhận diện lỗi đối chiếu đã ghi sổ; xử lý điều chỉnh đúng quyền, tránh post thêm trùng |

Mỗi test nên có **đầu vào, kết quả kỳ vọng, kết quả thực tế, số chứng từ, ảnh hoặc log, trạng thái PASS/EXCEPTION, người xử lý và lần kiểm lại**. Với kịch bản lỗi, điều kiện PASS của kiểm thử là hệ thống **phát hiện và xử lý ngoại lệ đúng**, không phải chứng từ lỗi được cưỡng bức post.

## 10. Mẫu báo cáo ngoại lệ trước khóa sổ

~~~text
Company code:  C100
Fiscal period: 11/2026
Cut-off:       30/11/2026
Extracted at:  <ngày, giờ và hệ thống nguồn>

Exception ID:  <mã theo dõi nội bộ>
Module/source: FI / MM / SD / PP / CO / interface
Doc reference: <document/item, document year, số chứng từ nguồn>
Business state: parked / blocked / not transferred / ...
Accounting:    posted? Y/N; company code; fiscal year; FI doc
Amount/currency: <giá trị, loại tiền, cơ sở tính>
Posting date:  <ngày thực tế hoặc ngày dự kiến có phê duyệt>
Root cause:    <log/chứng từ và nguyên nhân xác định>
Financial impact: <GR/IR, AR/AP, Revenue, COGS, Inventory, CO...>
Cut-off decision: post kỳ này / xử lý kỳ sau / accrual /
                  không cần accounting posting (có lý do)
Owner/approver: <vai trò, người được phân quyền>
Action/reference: <chứng từ xử lý hoặc task liên quan>
Recheck:       <sổ và chứng từ kiểm lại, thời điểm, PASS/OPEN>
~~~

Nên có các cột quản trị **độ ưu tiên**, **ngày cam kết xử lý** và **ngày thực tế đóng ngoại lệ**. Một dòng chỉ được đánh dấu hoàn thành khi có thể truy từ thông tin ban đầu đến chứng từ sau sửa. Với ngoại lệ được chấp nhận chuyển kỳ, ghi rõ **lý do cut-off, người phê duyệt và bước theo dõi**; không âm thầm xóa khỏi báo cáo.

## 11. Lỗi nhận định thường gặp

1. **Thấy số chứng từ là kết luận đã post.** Billing document, PO, parked journal và accounting document có bản chất khác nhau.
2. **Nhầm payment block với posting block.** Hóa đơn có thể đã ghi AP nhưng chưa được thanh toán.
3. **Nhìn vào ngày tạo chứng từ để đánh giá kỳ.** Posting date và kỳ tài chính mới là trọng tâm của nhiều báo cáo G/L; kiểm thêm điều kiện ghi nhận riêng của nghiệp vụ.
4. **Coi thiếu accounting document luôn là lỗi.** Cần biết nghiệp vụ có thực sự phải tạo FI document ở bước đó không.
5. **Cộng tổng các danh sách lỗi khác định nghĩa.** GR/IR còn mở, billing chưa chuyển và invoice payment blocked là ba nhóm có tác động khác nhau.
6. **Chạy lại interface không kiểm duplicate.** Retry có thể tạo hạch toán trùng nếu lần trước đã ghi đích nhưng phản hồi thất bại.
7. **Gỡ block để kịp khóa sổ.** Bỏ qua lý do kiểm soát có thể gây thanh toán sai, sai thuế hoặc sai tài khoản.
8. **Sửa số dư G/L bằng bút toán tay trước khi tìm chứng từ nguồn.** Có nguy cơ ghi trùng khi nguồn được post lại.
9. **Không xem reversals và kỳ đảo.** Tài liệu gốc tồn tại không chứng minh số dư tại cut-off vẫn còn.
10. **Khóa ngoại lệ khi chưa đọc lại sổ.** Tình trạng thành công trên job/log không thay cho đối chiếu chứng từ và số dư.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** PO có GR định giá 100 chiếc, tổng giá trị 8.000.000 VND và FI đã post. Invoice cùng giá trị chỉ ở trạng thái parked. Tại ngày khóa sổ, chứng từ nào đã ghi sổ và khoản nào còn chờ?

**Câu 2.** Một supplier invoice 4.500.000 VND có accounting document nhưng bị payment block. Có được đưa toàn bộ 4.500.000 VND vào nhóm “invoice chưa hạch toán” không?

**Câu 3.** SD billing 9.000.000 VND đã tạo; PGI đã hạch toán giá vốn 5.400.000 VND; accounting transfer của billing lỗi. Có thể xem doanh thu 9.000.000 VND đã nằm trong FI chỉ vì có billing number không?

**Câu 4.** Một chứng từ bán hàng phát sinh cuối tháng nhưng billing bị chặn đến đầu tháng sau. Những thông tin nào phải xác minh trước khi quyết định ghi nhận ở kỳ nào?

**Câu 5.** Một API báo lỗi timeout khi tạo journal. Người vận hành định gửi lại cùng payload. Cần kiểm gì để tránh trùng?

**Gợi ý tự đối chiếu:**

1. **GR đã post** theo giả định, làm tăng tồn và mở GR/IR 8.000.000 VND; **invoice parked chưa tạo AP posting** và cần phê duyệt/post đúng kỳ.
2. **Không.** Nếu FI/AP đã post thì vấn đề là điều kiện thanh toán bị chặn. Kiểm block reason và công nợ hiện có.
3. **Không.** Phải xem accounting status và FI document của billing. PGI và billing có thể tạo các bút toán khác nhau.
4. Kiểm **thời điểm giao/nghĩa vụ thực hiện, PGI, billing relevance, cut-off, chính sách ghi nhận doanh thu, kỳ kế toán, log/chứng từ và phê duyệt xử lý**.
5. Truy **business reference/idempotency key, log request, document đích đã tạo, company code, fiscal year, amount và trạng thái transaction**, rồi mới quyết định retry theo quy trình.

**Ghi nhớ khi làm SAP Functional:** kiểm một chứng từ cuối kỳ phải bắt đầu từ **loại giao dịch, trạng thái nghiệp vụ, yêu cầu ghi nhận và cut-off**; sau đó truy **chứng từ nguồn → trạng thái post/chuyển accounting → FI/CO document → số dư/kỳ → phê duyệt và chứng từ xử lý**. Chỉ đóng ngoại lệ sau khi đối chiếu được chứng từ thực tế và ảnh hưởng lên sổ sách.
