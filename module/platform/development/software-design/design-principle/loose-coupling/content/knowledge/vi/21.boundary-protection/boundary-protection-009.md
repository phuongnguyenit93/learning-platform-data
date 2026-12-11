# Quản lý vi phạm đang tồn tại và ngăn vi phạm mới

Một codebase lâu năm có thể đã tích lũy nhiều đường phụ thuộc vượt qua ranh giới module: controller gọi thẳng repository của module khác, domain import SDK, một package truy cập bảng dữ liệu do package khác sở hữu hoặc một module dùng kiểu nội bộ thay vì hợp đồng công khai. Những vi phạm này làm thay đổi nhỏ lan rộng, nhưng việc sửa tất cả cùng lúc thường không khả thi vì chúng nằm rải rác và có thể đang phục vụ luồng nghiệp vụ quan trọng.

**Quản lý vi phạm ranh giới** là quá trình nhận diện, ghi nhận, ưu tiên và giảm dần các phụ thuộc đi ngược quy tắc kiến trúc. **Ngăn vi phạm mới** là thiết lập cơ chế để thay đổi tiếp theo không làm tình trạng xấu hơn: quy tắc được kiểm tra tự động, ngoại lệ có owner và thời hạn, còn các module mới phải tuân thủ ranh giới ngay từ đầu.

Với thiết kế liên kết lỏng, mục tiêu không phải đạt một sơ đồ kiến trúc đẹp trên giấy. Mục tiêu là giữ cho mỗi thành phần có thể thay đổi trong phạm vi trách nhiệm của nó, đồng thời làm cho các phụ thuộc cần thiết đi qua hợp đồng rõ ràng. Một chiến lược thực tế thường bắt đầu bằng việc lập baseline hiện trạng, khóa không cho số vi phạm tăng thêm, sau đó xử lý từng nhóm có giá trị cao.

## 1. Vi phạm ranh giới là gì?

Ranh giới kiến trúc xác định thành phần nào sở hữu một năng lực, dữ liệu hoặc quyết định, và các thành phần khác được phép cộng tác với nó bằng cách nào. Một vi phạm xảy ra khi consumer vượt qua hợp đồng được công bố hoặc phụ thuộc vào chi tiết mà owner cần quyền thay đổi.

Ví dụ, module Order cần kiểm tra tồn kho. Hợp đồng công khai của Inventory cung cấp thao tác reserve. Nhưng Order lại import InventoryRepository và cập nhật trực tiếp bảng stock:

~~~text
Order Module
    |
    +----> InventoryRepository ----> inventory tables
    |
    +----> Inventory public contract
                  |
                  v
             Inventory Module
~~~

Đường gọi trực tiếp repository vượt qua ranh giới sở hữu. Order có thể bỏ qua quy tắc phân bổ, lock, reservation hoặc audit của Inventory. Khi Inventory thay schema hoặc cách tính số lượng khả dụng, Order cũng phải sửa.

Một số dạng vi phạm thường gặp:

- Import class, entity, repository hoặc package nội bộ của module khác.
- Gọi trực tiếp database hoặc bảng do thành phần khác sở hữu.
- Để domain/application phụ thuộc vào SDK, framework hoặc transport cụ thể.
- Chia sẻ mutable model khiến nhiều module cùng sửa trạng thái.
- Tạo vòng phụ thuộc giữa package hoặc module.
- Gọi API không công bố hoặc dựa vào thứ tự khởi tạo không được bảo đảm.
- Truyền exception, enum hoặc kiểu dữ liệu nội bộ qua public contract.
- Dùng một adapter hoặc shared utility để lách quy tắc ownership.
- Tạo ngoại lệ tạm thời nhưng không có người chịu trách nhiệm và ngày xem xét.

Không phải mọi import xuyên module đều là vi phạm. Import một public contract được công bố có thể là cách cộng tác hợp lệ. Cần phân biệt đường phụ thuộc được cho phép với đường phụ thuộc đi vào chi tiết nội bộ.

## 2. Bắt đầu bằng quy tắc kiến trúc có thể kiểm tra

Không thể quản lý vi phạm nếu quy tắc chỉ tồn tại trong suy nghĩ của một vài người. Hãy mô tả những điều được phép và không được phép theo dạng cụ thể.

Ví dụ, một module theo cấu trúc ports and adapters có thể áp dụng các quy tắc:

| Nguồn phụ thuộc | Đích phụ thuộc | Quy tắc |
|---|---|---|
| Domain | Domain cùng module | Cho phép |
| Domain | Application cùng module | Không cho phép nếu đảo chiều layering |
| Domain | Infrastructure, SDK, ORM | Cấm |
| Application | Domain và public ports | Cho phép |
| Application | Infrastructure implementation | Cấm |
| Infrastructure | Public ports và SDK cần thiết | Cho phép |
| Module Order | Public contract của Inventory | Cho phép |
| Module Order | Inventory repository/entity nội bộ | Cấm |
| Shared kernel | Domain type nhỏ được thống nhất | Cho phép có kiểm soát |
| Module bất kỳ | Database schema của module khác | Cấm truy cập trực tiếp |

Quy tắc cần trả lời:
- Module nào sở hữu dữ liệu và quyết định?
- Consumer được import những package nào?
- Thành phần nào được phép phụ thuộc vào framework hoặc SDK?
- Giao tiếp đồng bộ, event hay truy vấn read model được dùng trong trường hợp nào?
- Có cho phép dependency ngược hoặc vòng dependency không?
- Ai có quyền phê duyệt ngoại lệ?

Tránh viết quy tắc mơ hồ như “các module nên độc lập”. Hãy diễn đạt thành điều có thể phát hiện: package nào không được import package nào, module nào không được ghi vào schema nào, hoặc loại dependency nào chỉ được xuất hiện ở composition root.

## 3. Lập baseline hiện trạng trước khi sửa

Trong codebase đã tồn tại, lần chạy kiểm tra đầu tiên có thể phát hiện hàng trăm vi phạm. Nếu biến tất cả thành lỗi build ngay lập tức, nhóm có thể phải dừng công việc hoặc tạo một lượng ngoại lệ vội vàng.

Baseline là ảnh chụp có thể truy vết của các vi phạm hiện tại tại một thời điểm. Nó trả lời:
- Có bao nhiêu vi phạm?
- Vi phạm nào nằm ở module nào?
- Loại phụ thuộc nào bị vi phạm?
- File, package hoặc dependency path nào tạo ra vi phạm?
- Vi phạm nào đã được chấp nhận tạm thời?
- Vi phạm nào mới xuất hiện sau baseline?

Một bản ghi baseline nên có định danh ổn định, chẳng hạn rule ID cùng đường dẫn nguồn và đích. Không chỉ ghi một con số tổng vì số lượng có thể giảm ở nơi này và tăng ở nơi khác mà dashboard vẫn trông không đổi.

Ví dụ cấu trúc dữ liệu minh họa:

~~~json
{
  "baselineVersion": 1,
  "generatedAt": "2030-05-01T00:00:00Z",
  "violations": [
    {
      "id": "ARCH-ORDER-INV-001",
      "rule": "ORDER_MUST_NOT_IMPORT_INVENTORY_INTERNALS",
      "source": "modules/order/OrderService.ts",
      "target": "modules/inventory/internal/InventoryRepository.ts",
      "owner": "team-order",
      "status": "accepted-temporarily"
    }
  ]
}
~~~

Baseline cần được sinh bằng công cụ hoặc truy vấn có thể lặp lại. Ghi rõ phiên bản công cụ, rule set và cách chuẩn hóa đường dẫn để lần chạy sau có thể so sánh công bằng.

Baseline không phải danh sách cho phép vô thời hạn. Nó là điểm xuất phát để ngăn số vi phạm tăng và theo dõi việc xử lý nợ kiến trúc.

## 4. Dùng ratchet để không làm tình trạng xấu hơn

Một chiến lược hiệu quả là **ratchet**: giữ lại các vi phạm đã biết trong baseline nhưng làm CI thất bại nếu thay đổi tạo thêm vi phạm mới.

Quy trình:

1. Chạy bộ kiểm tra kiến trúc trên nhánh chính và lưu baseline.
2. Khi một pull request thay đổi code, chạy lại cùng rule set.
3. So sánh kết quả hiện tại với baseline.
4. Cho phép merge nếu không phát sinh vi phạm mới và các rule bắt buộc vẫn pass.
5. Khi một vi phạm cũ được sửa, cập nhật baseline để loại bỏ nó.
6. Không thêm vi phạm mới vào baseline chỉ để làm build xanh.

~~~text
                  Run architecture checks
                           |
                           v
                 Compare with baseline
                           |
               +-----------+-----------+
               |                       |
        New violations = 0       New violations > 0
               |                       |
               v                       v
          CI can pass             CI fails
               |
               v
      Remove fixed entries
        from baseline
~~~

Có thể đặt ngưỡng chặt hơn cho module mới: không cho bất kỳ vi phạm nào. Với module cũ, ratchet cho phép cải thiện từng bước mà không buộc sửa toàn bộ codebase ngay.

Cần so sánh theo định danh vi phạm ổn định, không chỉ so tổng số. Nếu một vi phạm cũ được di chuyển sang file khác, công cụ có thể coi nó là vi phạm mới; cần quy tắc chuẩn hóa hoặc quy trình xác minh thay đổi định danh. Ngược lại, không nên dùng ID quá rộng khiến một vi phạm mới bị coi nhầm là vi phạm cũ.

## 5. Phân loại và ưu tiên vi phạm

Không phải mọi vi phạm có mức độ rủi ro như nhau. Một import sai trong test helper có thể ít nguy hiểm hơn một đường ghi dữ liệu xuyên module trong luồng thanh toán.

Có thể đánh giá theo các chiều:

- **Ảnh hưởng đến tính đúng:** có thể bỏ qua invariant, làm sai dữ liệu hoặc tạo trạng thái không hợp lệ không?
- **Phạm vi lan truyền:** bao nhiêu consumer hoặc module phụ thuộc vào chi tiết đó?
- **Tần suất thay đổi:** source và target có thường xuyên thay đổi không?
- **Mức độ quan trọng nghiệp vụ:** vi phạm có nằm trong luồng quan trọng không?
- **Khó thay thế:** nếu thay implementation, cần sửa bao nhiêu thành phần?
- **Rủi ro vận hành/bảo mật:** có mở rộng quyền truy cập hoặc tạo điểm lỗi chung không?

Ví dụ phân loại:

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Module khác ghi trực tiếp dữ liệu nguồn, bỏ qua kiểm soát tiền hoặc quyền | Chặn thay đổi liên quan và lập kế hoạch xử lý ưu tiên |
| High | Domain import SDK hoặc module dùng repository nội bộ của owner | Lập owner, mục tiêu và mốc xử lý gần |
| Medium | Vòng dependency hoặc dùng shared mutable model | Tách contract, loại vòng và kiểm thử |
| Low | Phụ thuộc test utility hoặc package tiện ích chưa ổn định | Theo dõi và xử lý khi chạm vùng code |

Không nên dùng mức độ chỉ dựa trên số lượng file hoặc độ khó refactor. Hãy gắn mỗi vi phạm với hậu quả có thể xảy ra và phạm vi ảnh hưởng.

## 6. Ghi nhận ngoại lệ có kiểm soát

Một số vi phạm có thể chưa sửa ngay vì chi phí chuyển đổi, phụ thuộc nhà cung cấp, rủi ro migration hoặc giới hạn hệ thống cũ. Ngoại lệ có thể hợp lý nếu minh bạch và có thời hạn.

Một ngoại lệ nên có:
- Mã định danh hoặc ticket theo dõi.
- Quy tắc kiến trúc được miễn.
- Vị trí cụ thể và phạm vi miễn tối thiểu.
- Lý do kỹ thuật hoặc nghiệp vụ.
- Owner chịu trách nhiệm.
- Ngày tạo và ngày hết hạn/xem xét.
- Điều kiện để loại bỏ ngoại lệ.
- Kiểm soát bù đắp trong thời gian tồn tại.

Ví dụ:

~~~yaml
id: ARCH-EX-042
rule: ORDER_MUST_NOT_IMPORT_INVENTORY_INTERNALS
scope:
  - modules/order/legacy/LegacyStockBridge.ts
reason: "Luồng cũ đang được chuyển sang InventoryPort theo từng tenant."
owner: team-order
createdAt: 2030-05-01
reviewBy: 2030-06-15
removalCondition: "All tenants use InventoryPort."
compensatingControl: "Read-only access; no direct writes."
~~~

Ngoại lệ phải giới hạn theo file, package hoặc rule cụ thể. Tránh miễn cả một module nếu chỉ một adapter cũ cần tạm thời đi qua ranh giới.

Ngoại lệ hết hạn nên làm CI cảnh báo hoặc thất bại theo chính sách. Không tự động gia hạn hàng loạt mà không có người xem xét. Nếu lý do vẫn còn, owner cần cập nhật bằng chứng và thời hạn mới.

## 7. Chọn nơi chặn vi phạm mới

Quy tắc nên được kiểm tra ở nơi sớm và gần với thay đổi nhất có thể.

Các lớp bảo vệ có thể gồm:

**Compile-time hoặc module system.** Package exports, visibility, access modifiers và cấu trúc project ngăn consumer import internal implementation.

**Architecture tests.** Công cụ kiểm tra dependency graph, layering, package direction, vòng phụ thuộc và naming convention.

**Static analysis/linter.** Rule cấm import package, cấm dùng một namespace hoặc yêu cầu dependency đi qua port.

**CI gate.** Chạy rule bắt buộc trên pull request, so sánh với baseline và từ chối vi phạm mới.

**Code review.** Reviewer kiểm tra ownership, hợp đồng và lý do của dependency mới; review bổ sung cho ngoại lệ.

**Runtime/observability.** Log, trace và audit giúp phát hiện đường truy cập dữ liệu hoặc giao tiếp không đi qua contract như thiết kế.

Không nên chỉ dựa vào code review thủ công cho quy tắc có thể kiểm tra tự động. Cũng không nên chỉ dựa vào linter nếu ranh giới liên quan đến semantics như quyền sở hữu dữ liệu, tính nguyên tử hoặc thứ tự event.

## 8. Kiểm thử dependency rule tự động

Ví dụ một architecture test có thể bảo đảm domain không import infrastructure:

~~~ts
import { describe, expect, it } from "vitest";
import { findImports } from "./architecture-test-support";

describe("architecture boundaries", () => {
  it("keeps domain independent from infrastructure", async () => {
    const imports = await findImports("src/domain");

    const forbidden = imports.filter(item =>
      item.target.startsWith("src/infrastructure/")
    );

    expect(forbidden).toEqual([]);
  });
});
~~~

Đây là pseudo-code minh họa; findImports là helper của dự án, không phải API mặc định của Vitest. Công cụ thực tế có thể dùng dependency-cruiser, Madge, ESLint, ArchUnit hoặc cơ chế module boundary của build system.

Một rule khác có thể cấm Order import thư mục internal của Inventory:

~~~ts
const forbiddenPatterns = [
  {
    from: "modules/order/**",
    to: "modules/inventory/internal/**"
  }
];
~~~

Các rule cần được kiểm tra bằng một fixture cố tình vi phạm để chứng minh chúng thực sự bắt được dependency sai. Đồng thời cần có fixture hợp lệ để tránh rule quá rộng chặn cả public contract.

## 9. Đừng để public contract trở thành đường lách

Nếu chỉ cấm import thư mục internal, nhóm có thể chuyển entity nội bộ sang thư mục public và tiếp tục làm rò rỉ implementation.

Một contract có trách nhiệm cần:
- Được thiết kế theo capability hoặc nhu cầu consumer.
- Có kiểu dữ liệu và semantics ổn định.
- Không phơi bày repository, ORM entity, SDK client hoặc mutable state.
- Có owner chịu trách nhiệm tương thích.
- Có kiểm thử consumer/provider.
- Không cung cấp quyền ghi tùy tiện vào dữ liệu owner.

Ví dụ, không nên đổi InventoryRepository thành InventoryPublicRepository rồi export toàn bộ CRUD. Hãy công bố thao tác nghiệp vụ:

~~~ts
interface InventoryPort {
  reserve(command: ReserveItemsCommand): Promise<ReserveResult>;
  getAvailability(query: AvailabilityQuery): Promise<Availability>;
}
~~~

Contract giữ các quyết định tồn kho trong Inventory. Consumer yêu cầu năng lực, không điều khiển cách owner thực hiện.

## 10. Sửa vi phạm theo hướng thay thế phụ thuộc

Khi xử lý một vi phạm, hãy sửa nguyên nhân thay vì chỉ đổi vị trí import.

Ví dụ, Order đang truy cập repository của Inventory. Các bước chuyển đổi có thể là:

1. Xác định consumer thực sự cần dữ liệu hoặc hành vi nào.
2. Xác định owner và bất biến mà Inventory phải bảo vệ.
3. Thiết kế port hoặc API theo nhu cầu consumer.
4. Viết adapter trong lớp phù hợp để gọi owner.
5. Chuyển consumer sang hợp đồng mới.
6. Thêm contract test và kiểm thử hành vi quan trọng.
7. Loại bỏ đường truy cập trực tiếp cũ.
8. Cập nhật baseline và theo dõi các consumer còn lại.

Không nên tạo một interface chỉ đổi tên repository rồi giữ nguyên quyền truy cập bảng. Hợp đồng mới phải bảo vệ quyền sở hữu và giảm hiểu biết của consumer về implementation.

Với vi phạm domain import SDK, có thể chuyển kiểu SDK và mapping sang infrastructure adapter, định nghĩa port do application kiểm soát và tiêm implementation ở composition root.

## 11. Xử lý nợ kiến trúc theo từng vùng

Một codebase lớn có thể có nhiều nhóm vi phạm. Chia việc theo vùng giúp kiểm soát phạm vi và đo tiến triển.

Các cách chia:
- Theo module owner: mỗi nhóm xử lý vùng mình sở hữu.
- Theo loại vi phạm: direct database access, forbidden imports, dependency cycles, leaked SDK types.
- Theo luồng nghiệp vụ: checkout, onboarding, billing hoặc reporting.
- Theo mức độ rủi ro: critical trước, low-risk sau.
- Theo điểm chạm: chỉ sửa vi phạm khi đang thay đổi một file hoặc module liên quan.

Có thể áp dụng chiến lược **boy scout rule** có kiểm soát: khi sửa một vùng, không tạo vi phạm mới và nếu phạm vi hợp lý thì loại bỏ một vi phạm cũ. Tuy nhiên, không nên biến mọi pull request thành một đợt refactor không giới hạn. Mỗi thay đổi cần có mục tiêu và ranh giới review rõ.

Một backlog tốt ghi nhận:
- Vi phạm và vị trí.
- Tác động và mức độ ưu tiên.
- Owner.
- Phương án sửa.
- Ước lượng hoặc phụ thuộc migration.
- Điều kiện hoàn tất.
- Trạng thái và ngày xem xét.

## 12. Ngăn vòng phụ thuộc và dependency lan truyền

Một vi phạm có thể tạo vòng phụ thuộc:

~~~text
Order ---> Inventory
  ^           |
  |           v
  +-------- Pricing
~~~

Vòng khiến thay đổi một module có thể kéo theo nhiều module khác, gây khó khăn cho build, test và triển khai. Nếu một dependency cycle xuất hiện, đừng chỉ thêm rule miễn trừ. Hãy tìm phần hợp đồng hoặc quyết định chung đang bị đặt sai.

Một số cách xử lý:
- Đưa abstraction về phía consumer hoặc owner phù hợp.
- Tạo event khi consumer chỉ cần biết một sự kiện đã xảy ra.
- Tách query model khỏi write model.
- Đặt orchestration tại application layer có trách nhiệm.
- Chuyển shared concept nhỏ vào module chung có ownership rõ, nếu thực sự ổn định.
- Loại dependency ngược bằng cách truyền dữ liệu qua port hoặc callback.

Không nên tạo một Shared module khổng lồ để phá vòng. Nếu mọi module đều phụ thuộc vào shared package chứa các entity và service thay đổi thường xuyên, coupling chỉ được chuyển đến một nơi khác.

## 13. Kiểm soát truy cập dữ liệu xuyên module

Một trong những vi phạm có tác động lớn là nhiều module cùng ghi dữ liệu nguồn. Quy tắc cần xác định rõ write authority.

Ví dụ:
- Inventory sở hữu quantity, reservation và allocation.
- Order sở hữu trạng thái đơn và quyết định xác nhận đơn.
- Payment sở hữu trạng thái giao dịch và refund.
- Reporting có thể sở hữu read model riêng được cập nhật qua event.

Có thể cho phép consumer đọc projection đã công bố nếu hợp đồng nêu rõ freshness, version và giới hạn. Nhưng quyền ghi nguồn cần ở owner.

Kiểm soát có thể được triển khai bằng:
- Database credential theo service hoặc schema.
- View/read replica cho nhu cầu đọc.
- Repository chỉ nằm trong package owner.
- Architecture test cấm import data access layer của module khác.
- Audit log hoặc query monitoring để phát hiện truy cập trái ranh giới.
- Migration theo giai đoạn để chuyển các luồng ghi cũ.

Nếu nhiều module dùng chung một database vật lý, vẫn có thể bảo vệ ownership ở cấp schema, quyền truy cập và code boundary. Tách database vật lý không phải điều kiện duy nhất để có quyền sở hữu rõ.

## 14. Đo lường tiến độ và chất lượng ranh giới

Số lượng vi phạm giảm là một chỉ số hữu ích, nhưng không đủ. Nhóm có thể giảm số import bị cấm bằng cách chuyển code sang một package trung gian nhưng không giảm coupling thực tế.

Nên theo dõi nhiều tín hiệu:

| Chỉ số | Điều nó phản ánh |
|---|---|
| Tổng vi phạm theo rule | Quy mô nợ kiến trúc |
| Vi phạm mới mỗi tuần/sprint | Khả năng ngăn tình trạng xấu thêm |
| Vi phạm đã xử lý | Tốc độ giảm nợ |
| Ngoại lệ đang hiệu lực/quá hạn | Mức độ phụ thuộc vào miễn trừ |
| Số dependency cycle | Mức độ phụ thuộc vòng |
| Consumer phụ thuộc internal API | Mức độ rò rỉ implementation |
| Số module ghi dữ liệu ngoài owner | Rủi ro quyền sở hữu |
| Số lần cần deploy đồng thời | Tác động của coupling lên phát hành |
| Thời gian xử lý thay đổi hợp đồng | Khả năng thay đổi độc lập |

Cần giữ định nghĩa chỉ số ổn định qua các lần đo. Nếu rule set thay đổi, hãy ghi nhận phiên bản rule và giải thích chênh lệch để tránh so sánh sai.

Kết hợp số liệu tĩnh với review thay đổi thực tế: khi một module thay schema hoặc SDK, cần bao nhiêu consumer sửa? Đây là bằng chứng trực tiếp về phạm vi ảnh hưởng.

## 15. Vai trò và trách nhiệm

Quản lý vi phạm không nên trở thành công việc không có owner.

| Vai trò | Trách nhiệm |
|---|---|
| Module owner | Xác nhận contract, xử lý vi phạm trong module và review ngoại lệ |
| Architecture owner | Duy trì quy tắc, baseline và quyết định tranh chấp ranh giới |
| Developer | Không tạo dependency mới trái quy tắc, bổ sung test và cập nhật backlog |
| CI/platform owner | Duy trì công cụ, rule execution và báo cáo |
| Reviewer | Kiểm tra dependency mới, semantics và phạm vi ngoại lệ |
| Product/domain owner | Xác nhận tác động nghiệp vụ khi thay đổi ownership hoặc workflow |

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Điều quan trọng là mỗi vi phạm và ngoại lệ đều có người chịu trách nhiệm.

Không nên dùng architecture gate như một hình phạt. Nếu rule liên tục chặn thay đổi hợp lệ, có thể rule đang sai, contract chưa rõ hoặc quy trình ngoại lệ quá chậm. Hãy xem phản hồi của developer như tín hiệu để cải thiện quy tắc mà vẫn giữ nguyên mục tiêu bảo vệ ranh giới.

## 16. Khi nào nên chặn ngay, khi nào xử lý theo lộ trình?

Không phải mọi vi phạm đều cần cùng một chính sách.

Có thể chặn ngay khi:
- Một thay đổi mới tạo dependency vào private implementation.
- Một module mới ghi trực tiếp dữ liệu do module khác sở hữu.
- Domain/application import SDK hoặc framework bị cấm.
- Một vòng dependency mới xuất hiện.
- Một thay đổi làm public contract lộ secret, mutable internal entity hoặc quyền không phù hợp.

Có thể quản lý theo lộ trình khi:
- Vi phạm đã tồn tại trong code cũ và chưa bị mở rộng.
- Việc di chuyển cần nhiều consumer hoặc migration dữ liệu.
- Hệ thống cũ chưa có adapter thay thế.
- Có rủi ro vận hành nếu thay đổi toàn bộ cùng lúc.
- Một dependency bên ngoài chưa thể thay ngay nhưng có biện pháp kiểm soát.

Trong cả hai trường hợp, cần ghi nhận quyết định và phạm vi. “Legacy” không phải lý do đủ để miễn vĩnh viễn; nó chỉ giải thích vì sao cần kế hoạch chuyển đổi.

## 17. Ví dụ tổng hợp: từ baseline đến ratchet

Giả sử architecture test phát hiện 40 import từ Order sang Inventory internal. Nhóm chưa thể sửa tất cả ngay.

**Bước 1: tạo baseline.** Lưu danh sách 40 vị trí cùng rule ID và owner.

**Bước 2: bật ratchet.** CI cho phép các vị trí đã biết nhưng từ chối import mới.

**Bước 3: phân loại.** 5 vị trí có quyền ghi dữ liệu trực tiếp được xếp critical; 20 vị trí chỉ đọc entity nội bộ xếp high; 15 vị trí dùng type helper cũ được xem xét sau.

**Bước 4: thiết kế contract.** Inventory công bố ReserveItems và AvailabilityQuery, đồng thời định nghĩa DTO không phụ thuộc ORM.

**Bước 5: chuyển đổi theo consumer.** Mỗi nhóm use case chuyển sang port, thêm contract tests và xóa import cũ.

**Bước 6: cập nhật baseline.** Mỗi khi một import được loại bỏ, baseline giảm đúng entry đó. Nếu số vi phạm tăng, CI thất bại.

**Bước 7: đóng ngoại lệ.** Các vị trí còn lại có owner và ngày xem xét. Khi điều kiện migration đạt, xóa ngoại lệ và loại dependency cũ.

Kết quả mong muốn không chỉ là số 40 giảm về 0. Order không còn hiểu cấu trúc bảng hoặc quy tắc phân bổ nội bộ của Inventory; Inventory có thể thay implementation trong phạm vi contract mà không buộc Order sửa theo.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Bật mọi rule ở chế độ fail ngay trên codebase cũ | Chặn toàn bộ công việc hoặc tạo miễn trừ vội vàng | Tạo baseline và ratchet |
| Chỉ lưu tổng số vi phạm | Không truy được vị trí và không phân biệt vi phạm mới | Lưu định danh, source, target và rule |
| Tự động thêm mọi vi phạm mới vào baseline | CI luôn xanh nhưng nợ tăng | Chỉ cập nhật baseline khi xác nhận đã loại bỏ hoặc có quyết định được duyệt |
| Ngoại lệ không có owner hoặc ngày hết hạn | Miễn trừ trở thành vĩnh viễn | Owner, scope và review date bắt buộc |
| Cấm import nhưng cho phép lộ entity qua public API | Vi phạm chỉ chuyển vị trí | Kiểm tra semantics và ownership của contract |
| Tạo Shared module để phá mọi dependency cycle | Coupling tập trung vào shared package | Đặt abstraction theo owner và capability |
| Chỉ đếm số import | Không phản ánh quyền ghi hoặc tác động nghiệp vụ | Kết hợp dependency graph, data ownership và release evidence |
| Refactor quá rộng trong một pull request | Khó review, rủi ro regression | Chia theo vùng và điều kiện hoàn tất |
| Chỉ dựa vào code review thủ công | Quy tắc bị bỏ sót hoặc áp dụng không nhất quán | Tự động hóa rule có thể kiểm tra |
| Dùng CI gate như mục tiêu thay vì bảo vệ contract | Rule sai gây cản trở và mất niềm tin | Đo false positive, xem xét và cải thiện rule |
| Không kiểm tra dependency mới trong module mới | Nợ kiến trúc tiếp tục tăng | Module mới bắt đầu với zero-violation policy |

## 19. Quy trình quản lý vi phạm và ngăn phát sinh mới

Một quy trình vận hành có thể gồm:

1. **Công bố quy tắc:** mô tả ranh giới, ownership và dependency direction theo dạng kiểm tra được.
2. **Quét codebase:** chạy static analysis hoặc architecture tests trên nhánh chính.
3. **Tạo baseline:** lưu từng vi phạm với định danh, rule, source, target và owner.
4. **Phân loại rủi ro:** ưu tiên vi phạm ảnh hưởng dữ liệu, invariant, bảo mật và khả năng phát hành.
5. **Bật ratchet:** CI chặn vi phạm mới, giữ lại vi phạm cũ có kiểm soát.
6. **Tạo backlog:** gắn phương án sửa, owner, thời hạn và điều kiện hoàn tất.
7. **Sửa theo vùng:** thay dependency trực tiếp bằng contract, adapter hoặc event phù hợp.
8. **Quản lý ngoại lệ:** giới hạn scope, có lý do và ngày xem xét.
9. **Cập nhật baseline:** chỉ xóa entry đã được xác minh là không còn vi phạm.
10. **Đo và xem xét:** theo dõi xu hướng, false positive, ngoại lệ quá hạn và tác động lên thay đổi thực tế.

Quy trình này cần được tích hợp vào nhịp phát triển bình thường. Không cần chờ một dự án tái cấu trúc lớn mới bắt đầu ngăn vi phạm mới.

## 20. Checklist review

Khi review một thay đổi hoặc một chính sách kiến trúc, hãy hỏi:

- [ ] Ranh giới và dependency direction đã được mô tả đủ cụ thể chưa?
- [ ] Vi phạm có định danh và vị trí để truy vết không?
- [ ] Baseline có phản ánh trạng thái hiện tại và phiên bản rule set không?
- [ ] CI có chặn vi phạm mới mà không buộc sửa toàn bộ nợ cũ ngay không?
- [ ] Module mới có chính sách không tạo vi phạm từ đầu không?
- [ ] Ngoại lệ có scope nhỏ, owner, lý do và ngày xem xét không?
- [ ] Việc sửa có thay thế phụ thuộc sai bằng hợp đồng đúng không?
- [ ] Public contract có tránh lộ internal entity, repository và SDK type không?
- [ ] Quyền ghi dữ liệu có thuộc owner không?
- [ ] Dependency cycle và đường truy cập vòng có được phát hiện không?
- [ ] Baseline chỉ giảm khi vi phạm đã thực sự được loại bỏ không?
- [ ] Có đo cả số vi phạm lẫn tác động lên thay đổi, deploy và consumer không?
- [ ] Có quy trình xem xét false positive và cải thiện rule không?

## Kết luận

Quản lý vi phạm đang tồn tại cần bắt đầu bằng quy tắc rõ, baseline có thể truy vết và phân loại theo tác động. Ratchet giúp chặn vi phạm mới trong khi nhóm xử lý nợ cũ theo từng vùng. Ngoại lệ chỉ hữu ích khi có phạm vi nhỏ, owner, lý do và thời hạn xem xét. Khi sửa, hãy thay đường phụ thuộc sai bằng contract do owner kiểm soát, đồng thời kiểm tra cả import, quyền ghi dữ liệu và semantics của public API. CI, architecture tests và code review phối hợp để bảo vệ ranh giới liên tục. Thành công được đo bằng việc giảm phạm vi ảnh hưởng khi thay đổi và tăng khả năng phát hành độc lập, không chỉ bằng một con số vi phạm thấp.
